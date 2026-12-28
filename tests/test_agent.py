import json
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from modules.voice_generator import VoiceGenerator
from modules.name_detector import NameDetector
from main import StudentAgent
from modules.notes_generator import NotesGenerator, split_transcript
from scheduler import ClassScheduler


class NotesTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = {"notes": {"output_dir": str(self.root)}}
        self.notes = NotesGenerator(self.config)
        self.notes.api_key = "test-only"

    def test_long_transcript_and_partial_failure(self):
        text = ("topic\n" * 1400) + "Final exam Friday"
        self.notes.add_segment(text)
        with patch.object(self.notes, "_call_llm", side_effect=["Overview", RuntimeError("secret")]) as call:
            with self.assertLogs("modules.notes_generator") as log:
                document = Path(self.notes.generate()).read_text(encoding="utf-8")
        self.assertEqual("".join(c.args[0] for c in call.call_args_list), text)
        self.assertIn("Overview", document)
        self.assertIn("Final exam Friday", document)
        self.assertNotIn("secret", document + str(log.output))
        self.assertEqual(self.notes.generate(), "")

    def test_split_without_whitespace(self):
        parts = list(split_transcript("Z" * 16001))
        self.assertEqual(list(map(len, parts)), [8000, 8000, 1])

    def test_unique_safe_names_and_local_fallback(self):
        self.notes.api_key = ""
        paths = []
        with patch.object(self.notes, "_call_llm") as provider:
            for _ in range(2):
                self.notes.add_segment("Review lecture")
                path = Path(self.notes.generate("../../Unit:1\\test?"))
                self.assertEqual(path.parent, self.root)
                self.assertIn("Review lecture", path.read_text(encoding="utf-8"))
                paths.append(path)
            provider.assert_not_called()
        self.assertNotEqual(*paths)

    def test_failed_save_keeps_segments(self):
        self.notes.add_segment("test segment")
        with patch.object(self.notes, "_call_llm", return_value="notes"):
            with patch.object(Path, "replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    self.notes.generate()
            self.assertEqual(list(self.root.iterdir()), [])
            self.assertTrue(self.notes.generate())

    def test_offline_cli_without_site_packages(self):
        source = self.root / "input.txt"
        source.write_text("Learning goal\n" * 900 + "Closing topic", encoding="utf-8")
        config = self.root / "config.json"
        config.write_text(json.dumps(self.config), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-S", "main.py", "--config", str(config),
             "--transcript", str(source), "--offline", "--subject", "Networks"],
            cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, text=True,
        )
        self.assertIn("Closing topic", Path(result.stdout.strip()).read_text(encoding="utf-8"))

    def test_empty_path_never_starts_agent(self):
        with patch.object(sys, "argv", ["main.py", "--transcript", "  "]):
            with patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                from main import main
                main()
        self.assertEqual(error.exception.code, 2)

    def test_incomplete_local_notes(self):
        self.notes.use_local_llm = True
        requests = Mock()
        with patch.dict(sys.modules, {"requests": requests}):
            for result in ({"done": False}, {"done": True, "done_reason": "length"}):
                requests.post.return_value.json.return_value = dict(result, response="partial")
                self.notes.add_segment("Original lecture")
                with self.assertLogs("modules.notes_generator"):
                    text = Path(self.notes.generate()).read_text(encoding="utf-8")
                self.assertIn("Original lecture", text)
                self.assertNotIn("partial", text)

    def test_binary_import(self):
        source = self.root / "binary"
        source.write_bytes(b"abc\x00def")
        with patch.object(self.notes, "_call_llm") as provider:
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                self.notes.generate_from_file(source)
            provider.assert_not_called()

    def test_config_errors(self):
        from main import load_config, main
        config = self.root / "settings.json"
        config.write_text("{}", encoding="utf-8-sig")
        self.assertEqual(load_config(config), {})
        for value in ("[", "[]"):
            config.write_text(value)
            with patch.object(sys, "argv", ["main.py", "--config", str(config),
                                            "--offline", "--transcript", "input.txt"]):
                with patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                    main()
            self.assertEqual(error.exception.code, 2)

    def test_import_destination(self):
        from main import main
        source = self.root / "lecture.txt"
        source.write_text("Lecture", encoding="utf-8-sig")
        destination = self.root / "course" / "week 1"
        with patch.object(sys, "argv", ["main.py", "--offline", "--transcript", str(source),
                                        "--output-dir", str(destination)]):
            with patch("builtins.print") as output:
                main()
        path = Path(output.call_args.args[0])
        self.assertEqual(path.parent, destination)
        self.assertTrue(path.is_file())

    def test_blank_import(self):
        source = self.root / "empty"
        source.write_text("  \n")
        with self.assertRaises(ValueError):
            self.notes.generate_from_file(source)


class SessionTests(unittest.TestCase):
    def setUp(self):
        agent = self.agent = StudentAgent.__new__(StudentAgent)
        agent._session_lock = threading.Lock()
        agent._closing = threading.Event()
        agent._active = False
        agent.joiner = Mock()
        agent.listener = Mock()
        agent.responder = Mock(context_buffer=["old lecture"])
        agent.notes = Mock()

    def test_failed_join_closes_browser(self):
        self.agent.joiner.join.return_value = False
        self.agent.run_session("", "", "Example")
        self.agent.joiner.leave.assert_called_once()
        self.agent.listener.start.assert_not_called()

    def test_cleanup_after_audio_failure(self):
        self.agent.listener.start.side_effect = OSError
        with self.assertRaises(OSError):
            self.agent.run_session("", "", "Example")
        self.agent.joiner.leave.assert_called_once()
        self.agent.listener.stop.assert_called_once()
        self.assertFalse(self.agent._active)

    def test_cleanup_failure_does_not_prevent_saving(self):
        self.agent.listener.stop.side_effect = OSError
        self.agent.run_session("", "", "Example", 0)
        self.agent.notes.generate.assert_called_once_with(subject="Example")
        self.assertEqual(self.agent.responder.context_buffer, [])

    def test_overlap_and_shutdown(self):
        with self.agent._session_lock:
            self.agent.run_session("", "", "Second")
        self.agent.shutdown()
        self.agent.run_session("", "", "Late")
        self.agent.joiner.join.assert_not_called()


    def test_unavailable_voice_never_copies_reference(self):
        with tempfile.TemporaryDirectory() as folder, patch("modules.voice_generator.HAS_TTS", False):
            reference = Path(folder, "example.wav")
            reference.write_bytes(b"private fixture")
            output = Path(folder, "response.wav")
            voice = VoiceGenerator({"voice_cloning": {"reference_audio": str(reference)}})
            with self.assertRaises(RuntimeError):
                voice.synthesise("test", str(output))
            self.assertFalse(output.exists())

    def test_voice_failure_does_not_end_notes(self):
        self.agent.stt = Mock()
        self.agent.detector = Mock()
        self.agent.voice = Mock()
        self.agent.output = Mock()
        self.agent.voice.synthesise.side_effect = RuntimeError()
        self.agent.listener.get_chunk.side_effect = [1, 2, KeyboardInterrupt]
        self.agent.stt.transcribe_chunk.side_effect = ["first", "second"]
        self.agent.detector.detect.side_effect = ["question", None]
        self.agent.run_session("", "", "Example")
        self.assertEqual(self.agent.notes.add_segment.call_count, 2)
        self.agent.output.play.assert_not_called()
        self.agent.notes.generate.assert_called_once()

    def test_passing_mentions_and_blank_triggers_stay_silent(self):
        for words in [["Sam"], [], [" "]]:
            detector = NameDetector({"student": {"trigger_words": words}})
            self.assertIsNone(detector.detect("Sam submitted a project."))
            self.assertIsNone(detector.detect("What is a matrix?"))


class ScheduleTests(unittest.TestCase):
    def test_sorted_week_and_bad_entries(self):
        entries = [{"day": "Monday", "time": t} for t in ("15:00", "25:99", "09:10")]
        entries += [{"day": "Wednesday", "time": "08:30"}, {"day": "invalid"}]
        scheduler = ClassScheduler({"schedule": entries}, Mock())
        self.assertIs(scheduler.get_next_class(datetime(2026, 1, 5, 8)), entries[2])
        self.assertIs(scheduler.get_next_class(datetime(2026, 1, 5, 16)), entries[3])
        self.assertIs(scheduler.get_next_class(datetime(2026, 1, 11, 16)), entries[2])

    def test_stop_is_isolated(self):
        one, two = (ClassScheduler({}, Mock()) for _ in range(2))
        for instance in (one, two):
            instance._register({"day": "Monday", "time": "12:30"})
        one.stop()
        self.assertEqual(len(two._scheduler.jobs), 1)
