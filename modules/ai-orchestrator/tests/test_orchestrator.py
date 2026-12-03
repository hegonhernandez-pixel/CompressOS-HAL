import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("orchestratord", ROOT / "src/orchestratord.py")
orch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orch)

class OrchestratorTests(unittest.TestCase):
    def test_unknown_action_rejected(self):
        with self.assertRaises(ValueError):
            orch.handle({"action": "shell", "command": "rm -rf /"})

    def test_generate_profile_allowlist(self):
        with self.assertRaises(ValueError):
            orch.handle({"action": "generate", "profile": "not-a-profile", "args": []})

    def test_output_path_stays_inside_output_root(self):
        with tempfile.TemporaryDirectory() as temp:
            previous = orch.CFG["OUTPUT_ROOT"]
            orch.CFG["OUTPUT_ROOT"] = temp
            try:
                with self.assertRaises(ValueError):
                    orch.safe_output("/etc/passwd")
                self.assertEqual(orch.safe_output("render.mp4"), Path(temp) / "render.mp4")
            finally:
                orch.CFG["OUTPUT_ROOT"] = previous

    def test_cache_tool_exists(self):
        self.assertTrue((ROOT / "src/cache_pages.py").is_file())

    def test_cache_preload_respects_budget(self):
        from importlib.util import spec_from_file_location, module_from_spec
        cache_spec = spec_from_file_location("cache_pages", ROOT / "src/cache_pages.py")
        cache = module_from_spec(cache_spec)
        cache_spec.loader.exec_module(cache)
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "model.bin"
            model.write_bytes(b"x" * (1024 * 1024))
            report = cache.inspect_file(model, 50, 128 * 1024, warm=True)
            self.assertEqual(report["requested_bytes"], 128 * 1024)
            self.assertLessEqual(report["resident_bytes"], 128 * 1024)


if __name__ == "__main__":
    unittest.main()
