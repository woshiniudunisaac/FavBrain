"""Cross-platform desktop packager for FavBrain (PyInstaller + macOS .dmg/.zip + Windows .zip).

Domain: Release Packaging & Smoke Verification
IO: Runs PyInstaller to bundle standalone runtime + web/skills assets, executes --headless-smoke
    against the built binary, packages platform archives, and writes SHA256SUMS.txt.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from favbrain import __version__  # noqa: E402

MACOS_README_TEXT = """FavBrain 桌面版 — macOS 首次打开说明（5 秒放行）
================================================

感谢下载 FavBrain（开源免费、100% 本地运行、零 Python / 零 API Key 即可体验）。

一、安装步骤
1. 将左侧的 FavBrain.app 拖入右侧的 Applications（应用程序）文件夹。
2. 在「应用程序」中双击 FavBrain.app，等待 1~2 秒后浏览器会自动打开本地工作台（http://127.0.0.1:8765）。
3. 首次打开会自动写入 3 条中文演示收藏与 1 份可复制的 SKILL.md；所有数据保存在 ~/.favbrain。
4. 用完后可在网页右上角点击「退出服务 / Quit」安全关闭本地服务。

二、首次打开遇到 macOS「无法验证开发者 / 已损坏」提示怎么办？
因为这是个人开源项目、未购买苹果年度付费公证证书，macOS Gatekeeper 默认会拦截首次启动。
任选以下任意一种方式 5 秒放行：

方法 1（推荐，点两下）：
- 在「应用程序」里对 FavBrain.app 点【右键 → 打开】→ 弹窗中点「打开」。

方法 2（macOS Sequoia / Sonoma 系统设置）：
- 双击被拦后，打开「系统设置 → 隐私与安全性」→ 向下滚动找到 FavBrain → 点击「仍要打开」。

方法 3（终端一行命令移除隔离属性）：
  xattr -cr /Applications/FavBrain.app

三、开源仓库与问题反馈
https://github.com/woshiniudunisaac/FavBrain
"""

WINDOWS_README_TEXT = """FavBrain 桌面版 — Windows 首次打开说明
================================================

感谢下载 FavBrain（开源免费、100% 本地运行、零 Python / 零 API Key 即可体验）。

一、使用步骤
1. 请先将整个压缩包完整解压到任意目录（不要直接在压缩包预览窗口里双击运行）。
2. 进入解压后的 FavBrain 文件夹，双击 FavBrain.exe。
3. 等待 1~2 秒，默认浏览器会自动打开本地工作台（http://127.0.0.1:8765）。
4. 首次启动会自动写入 3 条中文演示收藏与 1 份可复制的 SKILL.md；所有数据保存在当前用户目录的 .favbrain 文件夹。
5. 用完后可在网页右上角点击「退出服务 / Quit」安全关闭本地服务。

二、首次运行遇到 Windows SmartScreen「Windows 已保护你的电脑」怎么办？
因为这是个人开源项目、未购买付费 EV 代码签名证书，Windows SmartScreen 可能会弹出蓝屏提示：
- 点击弹窗中的「更多信息（More info）」→ 点击「仍要运行（Run anyway）」即可正常启动。

三、开源仓库与问题反馈
https://github.com/woshiniudunisaac/FavBrain
"""


def detect_arch(override: str | None = None) -> str:
    if override:
        return override.strip().lower()
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("x86_64", "amd64", "x64"):
        return "x64"
    return machine or "unknown"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_sha256sums(output_dir: Path, artifact_paths: list[Path]) -> Path:
    sums_path = output_dir / "SHA256SUMS.txt"
    lines = [f"{sha256_file(p)}  {p.name}" for p in sorted(artifact_paths, key=lambda x: x.name)]
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sums_path


def run_cmd(cmd: list[str], *, cwd: Path = REPO_ROOT) -> None:
    print(f"+ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def run_pyinstaller(work_dir: Path, dist_dir: Path, spec_dir: Path) -> None:
    sep = os.pathsep
    web_src = REPO_ROOT / "favbrain" / "web"
    skills_src = REPO_ROOT / "skills"
    launcher_entry = REPO_ROOT / "favbrain" / "desktop_launcher.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "FavBrain",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--add-data",
        f"{web_src}{sep}favbrain/web",
        "--add-data",
        f"{skills_src}{sep}skills",
        "--collect-submodules",
        "favbrain",
    ]
    if sys.platform == "darwin":
        cmd.extend(["--osx-bundle-identifier", "io.github.woshiniudunisaac.favbrain"])
    cmd.append(str(launcher_entry))
    run_cmd(cmd)


def smoke_test_binary(binary_path: Path) -> None:
    if not binary_path.is_file():
        raise FileNotFoundError(f"Built desktop binary not found: {binary_path}")
    with tempfile.TemporaryDirectory(prefix="favbrain_pkg_smoke_") as tmp_dir:
        smoke_data = Path(tmp_dir) / "data"
        cmd = [str(binary_path), "--headless-smoke", "--data-dir", str(smoke_data)]
        print(f"+ {' '.join(cmd)}", flush=True)
        proc = subprocess.run(
            cmd,
            cwd=tmp_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"Smoke test failed (exit {proc.returncode}) for {binary_path}\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        if not (smoke_data / "favbrain.sqlite3").is_file():
            raise RuntimeError(f"Smoke test did not create SQLite DB in {smoke_data}")
        print(f"OK: packaged binary smoke test passed ({binary_path.name})", flush=True)


def package_macos(dist_dir: Path, output_dir: Path, *, version: str, arch: str, run_smoke: bool) -> list[Path]:
    app_bundle = dist_dir / "FavBrain.app"
    if not app_bundle.is_dir():
        raise FileNotFoundError(f"Expected macOS app bundle not found: {app_bundle}")

    binary_path = app_bundle / "Contents" / "MacOS" / "FavBrain"
    if run_smoke:
        smoke_test_binary(binary_path)

    output_dir.mkdir(parents=True, exist_ok=True)
    dmg_path = output_dir / f"FavBrain-v{version}-macos-{arch}.dmg"
    zip_path = output_dir / f"FavBrain-v{version}-macos-{arch}.zip"

    with tempfile.TemporaryDirectory(prefix="favbrain_dmg_stage_") as stage_tmp:
        stage_dir = Path(stage_tmp) / "stage"
        stage_dir.mkdir(parents=True, exist_ok=True)

        staged_app = stage_dir / "FavBrain.app"
        shutil.copytree(app_bundle, staged_app, symlinks=True)
        os.symlink("/Applications", stage_dir / "Applications")
        (stage_dir / "首次打开说明-macOS.txt").write_text(MACOS_README_TEXT, encoding="utf-8")

        if dmg_path.exists():
            dmg_path.unlink()
        run_cmd(
            [
                "hdiutil",
                "create",
                "-volname",
                f"FavBrain v{version}",
                "-srcfolder",
                str(stage_dir),
                "-ov",
                "-format",
                "UDZO",
                str(dmg_path),
            ]
        )

        # Build companion .zip containing FavBrain.app + macOS first-open guide
        zip_stage = Path(stage_tmp) / "zip_stage"
        zip_root = zip_stage / f"FavBrain-v{version}-macos-{arch}"
        zip_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(app_bundle, zip_root / "FavBrain.app", symlinks=True)
        (zip_root / "首次打开说明-macOS.txt").write_text(MACOS_README_TEXT, encoding="utf-8")
        if zip_path.exists():
            zip_path.unlink()
        run_cmd(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(zip_root), str(zip_path)])

    return [dmg_path, zip_path]


def package_windows(dist_dir: Path, output_dir: Path, *, version: str, arch: str, run_smoke: bool) -> list[Path]:
    app_dir = dist_dir / "FavBrain"
    if not app_dir.is_dir():
        raise FileNotFoundError(f"Expected Windows dist folder not found: {app_dir}")

    binary_path = app_dir / "FavBrain.exe"
    if run_smoke:
        smoke_test_binary(binary_path)

    (app_dir / "首次打开说明-Windows.txt").write_text(WINDOWS_README_TEXT, encoding="utf-8")

    output_dir.mkdir(parents=True, exist_ok=True)
    zip_path = output_dir / f"FavBrain-v{version}-windows-{arch}.zip"
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(app_dir.rglob("*")):
            if file_path.is_file():
                arcname = Path("FavBrain") / file_path.relative_to(app_dir)
                zf.write(file_path, arcname.as_posix())

    return [zip_path]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build standalone FavBrain desktop bundle (.dmg / .zip).")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "dist" / "release",
        help="Directory to write release archives and SHA256SUMS.txt (default: dist/release)",
    )
    parser.add_argument(
        "--arch",
        type=str,
        default=None,
        help="Override target architecture label (default: auto-detected arm64/x64)",
    )
    parser.add_argument(
        "--skip-smoke",
        action="store_true",
        help="Skip running --headless-smoke on the built binary (not recommended)",
    )
    parser.add_argument(
        "--keep-build",
        action="store_true",
        help="Keep intermediate PyInstaller build/ and spec files",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    arch = detect_arch(args.arch)
    output_dir = args.output_dir.resolve()

    if sys.platform not in ("darwin", "win32"):
        print(f"Unsupported desktop build platform: {sys.platform} (expected darwin or win32)", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="favbrain_pyinstaller_") as tmp_root:
        tmp_path = Path(tmp_root)
        work_dir = REPO_ROOT / "build" / "pyinstaller" if args.keep_build else tmp_path / "work"
        dist_dir = REPO_ROOT / "dist" / "pyinstaller" if args.keep_build else tmp_path / "dist"
        spec_dir = REPO_ROOT / "build" / "spec" if args.keep_build else tmp_path / "spec"

        run_pyinstaller(work_dir, dist_dir, spec_dir)

        if sys.platform == "darwin":
            artifacts = package_macos(
                dist_dir,
                output_dir,
                version=__version__,
                arch=arch,
                run_smoke=not args.skip_smoke,
            )
        else:
            artifacts = package_windows(
                dist_dir,
                output_dir,
                version=__version__,
                arch=arch,
                run_smoke=not args.skip_smoke,
            )

    sums_path = write_sha256sums(output_dir, artifacts)
    print("\nBuilt desktop release artifacts:", flush=True)
    for item in [*artifacts, sums_path]:
        size_mb = item.stat().st_size / (1024 * 1024)
        print(f"  - {item.name} ({size_mb:.2f} MiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
