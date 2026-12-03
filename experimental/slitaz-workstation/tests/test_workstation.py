"""Offline tests for the SliTaz boot hooks, remaster logic, and CI gates."""

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import textwrap
import unittest


WORKSTATION = Path(__file__).resolve().parents[1]
WORKFLOW = WORKSTATION.parents[1] / ".github/workflows/slitaz-workstation.yml"
MIRROR = "/var/lib/tazpkg/mirror"
INDEX = "/var/lib/tazpkg/packages.info"
SWAP_HEADER = "Filename Type Size Used Priority\n"
ZRAM = "/dev/zram0 partition 4096 0 100\n"
READY = "COMPRESSOS_WORKSTATION_READY"
ZRAM_READY = "COMPRESSOS_ZRAM_READY"
FAILED = "COMPRESSOS_WORKSTATION_BOOT_FAILED"


class SandboxTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "bin").mkdir()
        self.env = {"PATH": f"{self.root / 'bin'}:/usr/bin:/bin", "LC_ALL": "C"}

    def write(self, path, content):
        target = self.root / path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        return target

    def stub(self, command, body):
        self.write(f"bin/{command}", "#!/bin/sh\nset -eu\n" + body).chmod(0o755)

    def redirect_paths(self, script, *paths):
        # Redirect only explicit system paths; leave shell and grep logic intact.
        pattern = "|".join(re.escape(path) for path in sorted(paths, key=len, reverse=True))
        return re.sub(pattern, lambda m: str(self.root) + m[0], script)

    def execute(self, *args):
        return subprocess.run(args, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=5)

    def assert_status(self, result, status):
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)


class FastRamBootTests(SandboxTest):
    def setUp(self):
        super().setUp()
        self.config = self.write("/etc/compresso/memory.conf", "PROFILE=zram-fast\n")
        self.disksize = self.write("/sys/block/zram0/disksize", "0\n")
        self.write("/proc/cmdline", "root=/dev/null\n")
        self.write("/proc/swaps", SWAP_HEADER)
        self.stub("modprobe", 'printf "modprobe %s\\n" "$*"')
        self.stub("stat", "echo ext2/ext3")
        self.stub("compresso-fast-ram", 'printf "fast-ram %s\\n" "$*"')

    def boot(self):
        source = (WORKSTATION / "compresso-arranque-memoria").read_text()
        source = self.redirect_paths(source, "/proc/cmdline", "/proc/swaps",
                                     "/etc/compresso/memory.conf", "/sys/block/zram0/disksize")
        return self.execute("/bin/sh", "-c",
                            source.replace("/usr/local/bin/compresso-fast-ram", "compresso-fast-ram"))

    def test_live_boot_loads_zram_and_invokes_fast_ram(self):
        result = self.boot()
        self.assert_status(result, 0)
        self.assertEqual(result.stdout,
                         f"modprobe zram\nfast-ram --config {self.config}\n")

    def test_opt_out_wins_even_with_both_boot_modes_requested(self):
        self.write("/proc/cmdline", "compresso_zswap=1 root=/dev/null compresso_ram=off\n")
        result = self.boot()
        self.assert_status(result, 0)
        self.assertEqual(result.stdout, "")

    def test_live_boot_skips_incompatible_profiles(self):
        for profile in ("zswap-first", "hybrid-exp", "zram-fast-extra"):
            with self.subTest(profile=profile):
                self.config.write_text(f"PROFILE={profile}\n")
                result = self.boot()
                self.assert_status(result, 0)
                self.assertEqual(result.stdout, "")

    def test_live_boot_preserves_existing_swap(self):
        for entry, diagnostic in ((ZRAM, ""), ("/swapfile file 4096 0 -2\n", "Existing swap preserved")):
            with self.subTest(entry=entry):
                self.write("/proc/swaps", SWAP_HEADER + entry)
                result = self.boot()
                self.assert_status(result, 0)
                self.assertEqual(result.stdout, "")
                if diagnostic:
                    self.assertIn(diagnostic, result.stderr)

    def test_unusable_zram_never_calls_fast_ram(self):
        for size in (None, "4096\n", "0\n"):
            with self.subTest(size=size):
                if size is None:
                    self.disksize.unlink()
                else:
                    self.disksize.write_text(size)
                if size == "0\n":
                    self.stub("modprobe", "echo modprobe-failed; exit 1")
                result = self.boot()
                self.assert_status(result, 1)
                self.assertNotIn("fast-ram", result.stdout)

    def test_installed_zswap_requires_its_explicit_profile_and_honors_opt_out(self):
        self.write("/proc/cmdline", "root=/dev/sda1 compresso_zswap=1\n")
        self.assert_status(self.boot(), 1)
        self.config.write_text("PROFILE=zswap-first\n")
        result = self.boot()
        self.assert_status(result, 0)
        self.assertEqual(result.stdout, f"fast-ram --config {self.config}\n")
        self.write("/proc/cmdline", "root=/dev/sda1 compresso_zswap=1 compresso_ram=off\n")
        result = self.boot()
        self.assert_status(result, 0)
        self.assertEqual(result.stdout, "")


class DesktopBootTests(SandboxTest):
    def setUp(self):
        super().setUp()
        self.write("/proc/cmdline", "root=/dev/null\n")
        self.write("/proc/swaps", SWAP_HEADER + ZRAM)
        self.write("/proc/meminfo", "MemTotal: 4096000 kB\n")
        self.write("/sys/block/zram0/disksize", "4194304\n")
        self.stub("pidof", "exit 0")
        self.stub("sleep", "exit 0")

    def verify(self, serial=True):
        source = (WORKSTATION / "verify-desktop").read_text()
        # A regular file models the serial byte stream using append redirections.
        source = re.sub(r">\s*/dev/ttyS0", ">> /dev/ttyS0", source)
        source = self.redirect_paths(source, "/dev/ttyS0", "/proc/cmdline", "/proc/swaps",
                                     "/proc/meminfo", "/sys/block/zram0/", "/sys/module/zswap/")
        serial_log = self.write("/dev/ttyS0", "")
        # Stub the character-device probe only. Keep the real file tests.
        probe = f'test() {{ if [ "$1" = -c ]; then return {int(not serial)}; fi; command test "$@"; }}\n'
        result = self.execute("/bin/sh", "-c", probe + source)
        return result, serial_log.read_text().splitlines()

    def test_ready_checkpoints_follow_diagnostics(self):
        result, lines = self.verify()
        self.assert_status(result, 0)
        self.assertIn("MemTotal: 4096000 kB", lines)
        self.assertIn("4194304", lines)
        self.assertEqual(lines[-2:], [ZRAM_READY, READY])

    def test_disk_swap_fails_even_with_zram_and_opt_out(self):
        self.write("/proc/cmdline", "root=/dev/null compresso_ram=off\n")
        for device in ("/dev/sda2", "/swapfile", "/dev/zram0-backup"):
            with self.subTest(device=device):
                self.write("/proc/swaps", SWAP_HEADER + ZRAM + f"{device} file 4096 0 -2\n")
                result, lines = self.verify()
                self.assert_status(result, 1)
                self.assertIn(f"{FAILED}:unexpected-disk-swap", lines)
                self.assertTrue(any(line.startswith(device + " ") for line in lines))
                self.assertNotIn(READY, lines)
                self.assertNotIn(ZRAM_READY, lines)

    def test_opt_out_reports_desktop_ready_without_zram_checkpoint(self):
        self.write("/proc/cmdline", "root=/dev/null compresso_ram=off\n")
        self.write("/proc/swaps", SWAP_HEADER)
        result, lines = self.verify()
        self.assert_status(result, 0)
        self.assertEqual(lines[-1], READY)
        self.assertNotIn(ZRAM_READY, lines)

    def test_missing_desktop_or_zram0_times_out(self):
        for missing in ("openbox", "lxpanel", "zram0"):
            with self.subTest(missing=missing):
                self.stub("pidof", f'[ "$1" != {missing} ]')
                self.write("/proc/swaps", SWAP_HEADER + (
                    ZRAM.replace("zram0", "zram1") if missing == "zram0" else ZRAM))
                result, lines = self.verify()
                self.assert_status(result, 1)
                self.assertEqual(lines[-1], f"{FAILED}:desktop-or-zram")
                self.assertNotIn(READY, lines)
                self.assertNotIn(ZRAM_READY, lines)

    def test_no_serial_device_skips_verification(self):
        result, lines = self.verify(serial=False)
        self.assert_status(result, 0)
        self.assertEqual(lines, [])


class RemasterTests(SandboxTest):
    def remaster_section(self, start, end):
        source = (WORKSTATION / "remaster.sh").read_text()
        return source.split(start, 1)[1].split(end, 1)[0]

    def install_packages(self, responses):
        # Execute the real chroot payload with a local tazpkg and fixture index.
        source = self.remaster_section("""chroot "$root" /bin/sh -ec '\n""", "\n'\n")
        mirror = self.write(MIRROR, "")
        index = self.write(INDEX, "")
        self.stub("tazpkg", f"""
case "$1" in
    recharge)
        n=$(wc -l < attempts)
        cat {shlex.quote(str(mirror))} >> attempts
        case "$n" in
{textwrap.indent(responses, "            ")}
        esac
        ;;
    get-install) echo "$2" >> installed ;;
    *) exit 2 ;;
esac
""".replace("INDEX_FILE", shlex.quote(str(index))))
        self.write("attempts", "")
        for app in ("amixer", "nano", "l3afpad", "python3", "node", "xarchiver", "unzip",
                    "unrar", "abiword", "gpicview", "tazinst", "tazusb", "mount", "losetup",
                    "lxtaz-dm", "openbox", "lxpanel"):
            self.stub(app, "exit 0")
        return self.execute("/bin/sh", "-ec", self.redirect_paths(source, MIRROR, INDEX))

    def test_mirrors_retry_on_failure_and_empty_index(self):
        result = self.install_packages(
            "0) exit 1 ;;\n1) : > INDEX_FILE ;;\n2) echo package-index > INDEX_FILE ;;")
        self.assert_status(result, 0)
        attempts = (self.root / "attempts").read_text().splitlines()
        self.assertEqual(len(attempts), 3)
        self.assertEqual(len(set(attempts)), 3)
        packages = (self.root / "installed").read_text().splitlines()
        self.assertIn("alsa-utils", packages)
        self.assertNotIn("ffmpeg", packages)

    def test_first_usable_mirror_stops_retries(self):
        result = self.install_packages("0) echo package-index > INDEX_FILE ;;\n*) exit 9 ;;")
        self.assert_status(result, 0)
        self.assertEqual(len((self.root / "attempts").read_text().splitlines()), 1)

    def test_missing_index_prevents_package_installation(self):
        result = self.install_packages("*) : > INDEX_FILE ;;")
        self.assert_status(result, 1)
        self.assertIn("Missing package index", result.stderr)
        self.assertFalse((self.root / "installed").exists())

    def icd_manifest(self, directory, name, library):
        manifest = {"file_format_version": "1.0.0",
                    "ICD": {"api_version": "1.3.0", "library_path": library}}
        self.write(f"{directory}/{name}.json", json.dumps(manifest))
        return manifest

    def discover_radv(self):
        source = self.remaster_section("""python3 - "$runtime" <<'PY'\n""", "\nPY\n")
        return self.execute(sys.executable, "-c",
                            self.redirect_paths(source, "/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d"),
                            str(self.root))

    def test_radv_selected_by_library_in_alternate_directory(self):
        self.icd_manifest("/usr/share/vulkan/icd.d", "radeon_icd.x86_64", "libvulkan_intel.so")
        expected = self.icd_manifest("/etc/vulkan/icd.d", "custom", "/vendor/lib/libvulkan_radeon.so")
        result = self.discover_radv()
        self.assert_status(result, 0)
        expected["ICD"]["library_path"] = "/opt/compresso/engine/lib/libvulkan_radeon.so"
        self.assertEqual(json.loads((self.root / "radeon.json").read_text()), expected)

    def test_no_radv_fails_without_writing_descriptor(self):
        self.icd_manifest("/usr/share/vulkan/icd.d", "radeon", "libvulkan_radeon.so.disabled")
        result = self.discover_radv()
        self.assert_status(result, 1)
        self.assertIn("RADV ICD descriptor not found", result.stderr)
        self.assertFalse((self.root / "radeon.json").exists())


class WorkflowTests(SandboxTest):
    def step(self, job, name):
        # These tests exercise literal shell steps without starting a runner.
        workflow = WORKFLOW.read_text()
        job_body = re.search(rf"(?ms)^  {re.escape(job)}:\n(.*?)(?=^  \S|\Z)", workflow)[1]
        step_body = re.search(rf"(?ms)^      - name: {re.escape(name)}\n(.*?)(?=^      - |\Z)", job_body)[1]
        return textwrap.dedent(step_body.split("        run: |\n", 1)[1])

    def checksum(self, artifact):
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        (artifact.parent / "SHA256SUMS").write_text(f"{digest}  {artifact.name}\n")

    def test_restored_binary_requires_executable_and_matching_checksum(self):
        for job, name in (("sd", "sd-cli"), ("ffmpeg", "ffmpeg")):
            for state in ("valid", "corrupt", "not executable", "no checksum"):
                with self.subTest(job=job, state=state):
                    artifact = self.write(f"engine-out/{name}", "original\n")
                    artifact.chmod(0o644 if state == "not executable" else 0o755)
                    self.checksum(artifact)
                    checksums = artifact.parent / "SHA256SUMS"
                    if state == "corrupt":
                        artifact.write_text("tampered\n")
                    elif state == "no checksum":
                        checksums.unlink()
                    output = self.write("github-output", "")
                    self.env.update(RUNNER_TEMP=str(self.root), GITHUB_OUTPUT=str(output))
                    result = self.execute("bash", "-e", "-c", self.step(job, "Verify restored binary"))
                    self.assert_status(result, 0)
                    valid = state == "valid"
                    self.assertEqual(output.read_text(), f"ready={str(valid).lower()}\n")
                    self.assertEqual(artifact.exists(), valid)
                    self.assertEqual(checksums.exists(), valid)

    def test_engine_preflight_checks_integrity_and_scale_vulkan(self):
        sd = self.write("engines/sd/sd-cli", "sd fixture\n")
        self.checksum(sd)
        self.env["RUNNER_TEMP"] = str(self.root)
        step = self.step("livecd", "Verify engine checkpoints")
        for filters, tampered, expected in (("scale_vulkan", False, 0),
                                            ("scale_vulkan_extra", False, 1),
                                            ("scale_vulkan", True, 1)):
            with self.subTest(filters=filters, tampered=tampered):
                ffmpeg = self.write("engines/ffmpeg/ffmpeg",
                                    f'#!/bin/sh\ntouch ffmpeg-ran\necho "{filters}"\n')
                self.checksum(ffmpeg)
                invoked = self.root / "ffmpeg-ran"
                invoked.unlink(missing_ok=True)
                if tampered:
                    ffmpeg.write_text(ffmpeg.read_text() + "# changed after checksum\n")
                result = self.execute("bash", "-e", "-c", step)
                self.assert_status(result, expected)
                self.assertEqual(invoked.exists(), not tampered)

    def test_qemu_ram_boundaries_and_required_checkpoints(self):
        self.checksum(self.write("dist/CompressOS-SliTaz-Workstation-x86_64.iso", "iso fixture"))
        # Fake QEMU writes the supplied serial output and stays alive until the step exits.
        self.stub("qemu-system-x86_64", 'cp guest.log dist/boot.log\nexec /bin/sleep 10')
        self.stub("sleep", "exec /bin/sleep 0.02")
        step = self.redirect_paths(self.step("livecd", "Boot LiveCD and check desktop and FastRAM"),
                                   "/proc/meminfo", "/dev/kvm")
        cases = (
            (4095, "", None, "Insufficient host RAM"),
            (4096, f"{ZRAM_READY}\n{READY}\n", 3072, None),
            (6143, f"{READY}\n", 3072, "Missing ZRAM checkpoint"),
            (6144, f"{ZRAM_READY}\n{READY}\n", 4096, None),
            (6144, f"{FAILED}:unexpected-disk-swap\n", 4096, FAILED),
        )
        for available, log, guest, error in cases:
            with self.subTest(available=available, log=log):
                self.write("/proc/meminfo", f"MemAvailable: {available * 1024} kB\n")
                self.write("guest.log", log)
                (self.root / "dist/boot.log").unlink(missing_ok=True)
                resources = self.root / "dist/qemu-resources.txt"
                resources.unlink(missing_ok=True)
                result = self.execute("bash", "-e", "-c", step)
                self.assert_status(result, int(error is not None))
                if error:
                    self.assertIn(error, result.stdout + result.stderr)
                if guest is None:
                    self.assertFalse(resources.exists())
                else:
                    self.assertIn(f"guest RAM={guest} MiB", resources.read_text())

    def test_runner_zswap_is_optional_and_requires_active_swap(self):
        self.env["RUNNER_TEMP"] = str(self.root)
        enabled = "/sys/module/zswap/parameters/enabled"
        knob = self.write(enabled, "N\n")
        self.stub("free", "echo memory-fixture")
        self.stub("swapon", "[ \"$1\" = --show ]")
        for supported, active, writable in (
            (False, True, True), (True, False, True), (True, True, False), (True, True, True),
        ):
            with self.subTest(supported=supported, active=active, writable=writable):
                if supported:
                    knob.write_text("N\n")
                else:
                    knob.unlink()
                self.write("/proc/swaps", SWAP_HEADER + (ZRAM if active else ""))
                attempt = self.root / "zswap-attempted"
                attempt.unlink(missing_ok=True)
                write = f'exec tee {shlex.quote(str(knob))}' if writable else "exit 1"
                # Constrain the fake sudo to this fixture; it never runs real sudo.
                self.stub("sudo", f'[ "$1" = tee ] && [ "$2" = {shlex.quote(str(knob))} ]\n'
                                  f"touch zswap-attempted\n{write}\n")
                for job in ("sd", "ffmpeg"):
                    with self.subTest(job=job):
                        attempt.unlink(missing_ok=True)
                        if supported:
                            knob.write_text("N\n")
                        step = self.step(job, "Inspect memory and enable zswap when supported")
                        result = self.execute("bash", "-e", "-c",
                                              self.redirect_paths(step, enabled, "/proc/swaps"))
                        self.assert_status(result, 0)
                        self.assertEqual(attempt.exists(), supported and active)
                        if supported:
                            self.assertEqual(knob.read_text(), "Y\n" if active and writable else "N\n")
                        self.assertIn("memory-fixture", (self.root / "memory.log").read_text())
