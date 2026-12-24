import tempfile
import unittest
import importlib
from pathlib import Path
from unittest import mock

import server
from sprechly import config


def write_asset_tree(asset_root):
    (asset_root / "index.html").parent.mkdir(parents=True)
    (asset_root / "index.html").write_text("", encoding="utf-8")
    (asset_root / "static" / "js").mkdir(parents=True)
    (asset_root / "static" / "js" / "main.js").write_text("", encoding="utf-8")
    (asset_root / "static" / "css").mkdir(parents=True)
    (asset_root / "static" / "css" / "main.css").write_text("", encoding="utf-8")
    (asset_root / "assets" / "voice-previews").mkdir(parents=True)


class BundledCertificateTests(unittest.TestCase):
    def test_windows_gets_the_bundled_certificates(self):
        environ = {}
        config.add_bundled_certificates(environ, os_name="nt")
        self.assertTrue(Path(environ["SSL_CERT_FILE"]).is_file())

    def test_a_configured_file_and_other_systems_are_left_alone(self):
        environ = {"SSL_CERT_FILE": "company.pem"}
        config.add_bundled_certificates(environ, os_name="nt")
        self.assertEqual(environ, {"SSL_CERT_FILE": "company.pem"})
        environ = {}
        config.add_bundled_certificates(environ, os_name="posix")
        self.assertEqual(environ, {})


class ConfigExtractionTests(unittest.TestCase):
    def test_server_reexports_config_values(self):
        self.assertEqual(server.ROOT, config.ROOT)
        self.assertEqual(server.ASSET_ROOT, config.ASSET_ROOT)
        self.assertEqual(server.DATA_DIR, config.DATA_DIR)
        self.assertEqual(server.CACHE_DIR, config.CACHE_DIR)
        self.assertEqual(server.LIBRARY_DIR, config.LIBRARY_DIR)
        self.assertEqual(server.STATS_PATH, config.STATS_PATH)
        self.assertEqual(server.VOCAB_DECK_CARDS_DIR, config.VOCAB_DECK_CARDS_DIR)
        self.assertEqual(server.SUPPORTED_VOICE_OPTIONS, config.SUPPORTED_VOICE_OPTIONS)
        self.assertEqual(server.DEFAULT_VOICE_INSTRUCTIONS, config.DEFAULT_VOICE_INSTRUCTIONS)

    def test_server_library_dir_patch_point_still_controls_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                self.assertEqual(
                    server.saved_item_path("demo"),
                    library_dir / "demo" / "item.json",
                )

    def test_server_vocab_cards_dir_patch_point_still_controls_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                self.assertEqual(
                    server.vocab_deck_card_path("card-12345678"),
                    cards_dir / "card-12345678.json",
                )

    def test_source_checkout_data_paths_preserve_existing_layout(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            source_root = Path(tmpdir)
            (source_root / "index.html").write_text("", encoding="utf-8")
            (source_root / "static" / "js").mkdir(parents=True)
            (source_root / "static" / "js" / "main.js").write_text("", encoding="utf-8")
            (source_root / "static" / "css").mkdir(parents=True)
            (source_root / "static" / "css" / "main.css").write_text("", encoding="utf-8")
            (source_root / "assets" / "voice-previews").mkdir(parents=True)

            paths = config.resolve_data_paths(environ={}, source_root=source_root)

        self.assertEqual(paths["data_dir"], source_root)
        self.assertEqual(paths["cache_dir"], source_root / ".cache")
        self.assertEqual(paths["library_dir"], source_root / "library")
        self.assertEqual(paths["app_data_dir"], source_root / ".data")

    def test_configured_data_dir_uses_installable_layout(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "sprechly-data"
            paths = config.resolve_data_paths(
                environ={"SPRECHLY_DATA_DIR": str(data_dir)},
                source_root=Path(tmpdir) / "source",
            )

        self.assertEqual(paths["data_dir"], data_dir)
        self.assertEqual(paths["cache_dir"], data_dir / "cache")
        self.assertEqual(paths["library_dir"], data_dir / "library")
        self.assertEqual(paths["app_data_dir"], data_dir)

    def test_user_scheme_asset_root_is_separate_from_default_user_data_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            interpreter_asset_root = tmp_root / "interpreter-prefix" / "share" / config.INSTALLED_ASSET_DIR_NAME
            (interpreter_asset_root / "index.html").parent.mkdir(parents=True)
            (interpreter_asset_root / "index.html").write_text("", encoding="utf-8")
            (interpreter_asset_root / "static" / "js").mkdir(parents=True)
            (interpreter_asset_root / "static" / "js" / "main.js").write_text("", encoding="utf-8")
            (interpreter_asset_root / "static" / "css").mkdir(parents=True)
            (interpreter_asset_root / "static" / "css" / "main.css").write_text("", encoding="utf-8")
            (interpreter_asset_root / "assets" / "voice-previews").mkdir(parents=True)

            user_base = tmp_root / "home" / ".local"
            user_asset_root = user_base / "share" / config.INSTALLED_ASSET_DIR_NAME
            (user_asset_root / "index.html").parent.mkdir(parents=True)
            (user_asset_root / "index.html").write_text("", encoding="utf-8")
            (user_asset_root / "static" / "js").mkdir(parents=True)
            (user_asset_root / "static" / "js" / "main.js").write_text("", encoding="utf-8")
            (user_asset_root / "static" / "css").mkdir(parents=True)
            (user_asset_root / "static" / "css" / "main.css").write_text("", encoding="utf-8")
            (user_asset_root / "assets" / "voice-previews").mkdir(parents=True)

            user_data_dir = config.resolve_user_data_dir(
                environ={},
                home=tmp_root / "home",
                platform="linux",
                os_name="posix",
            )
            resolved = config.resolve_asset_root(
                environ={},
                source_root=user_base / "lib" / "python3.12" / "site-packages",
                data_root=tmp_root / "interpreter-prefix",
                prefix=tmp_root / "interpreter-prefix",
                user_base=user_base,
            )

        self.assertEqual(resolved, user_asset_root)
        self.assertEqual(user_data_dir, tmp_root / "home" / ".local" / "share" / "sprechly")
        self.assertNotEqual(resolved, user_data_dir)
        self.assertFalse(config.path_is_relative_to(user_data_dir, resolved))
        self.assertFalse(config.path_is_relative_to(resolved, user_data_dir))

    def test_tool_venv_asset_root_wins_over_stale_user_scheme_assets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            user_base = tmp_root / "home" / ".local"
            stale_user_asset_root = user_base / "share" / config.INSTALLED_ASSET_DIR_NAME
            active_venv = user_base / "share" / "uv" / "tools" / "sprechly"
            active_venv_asset_root = active_venv / "share" / config.INSTALLED_ASSET_DIR_NAME
            write_asset_tree(stale_user_asset_root)
            write_asset_tree(active_venv_asset_root)

            resolved = config.resolve_asset_root(
                environ={},
                source_root=active_venv / "lib" / "python3.12" / "site-packages",
                data_root=active_venv,
                prefix=active_venv,
                user_base=user_base,
            )

        self.assertEqual(resolved, active_venv_asset_root)
        self.assertNotEqual(resolved, stale_user_asset_root)

    def test_asset_root_can_be_configured(self):
        asset_dir = Path("/tmp/sprechly-assets")

        self.assertEqual(
            config.resolve_asset_root(environ={"SPRECHLY_ASSET_DIR": str(asset_dir)}, source_root=Path("/missing")),
            asset_dir,
        )

    def test_server_host_default_ignores_generic_host_environment(self):
        args = server.parse_server_args([], environ={"HOST": "0.0.0.0"})

        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8000)

    @mock.patch.dict("os.environ", {"SPRECHLY_HOST": "127.0.0.1", "PORT": "8000"})
    def test_browser_opens_only_when_started_from_a_terminal(self):
        for argv, terminal, opened in (
            ([], True, ["http://127.0.0.1:8123"]),
            (["--host", "0.0.0.0"], True, ["http://127.0.0.1:8123"]),
            (["--no-browser"], True, []),
            ([], False, []),
            ([], None, []),
        ):
            stdout = mock.Mock()
            stdout.isatty.return_value = terminal
            with self.subTest(argv=argv, terminal=terminal), \
                    mock.patch.object(server, "hold_instance_lock"), \
                    mock.patch.object(server, "SprechlyServer") as bound, \
                    mock.patch.object(server, "serve") as serve, \
                    mock.patch.object(server.sys, "stdout", None if terminal is None else stdout), \
                    mock.patch.object(server, "Thread") as thread:
                bound.return_value.server_address = ("127.0.0.1", 8123)
                server.main(argv)
                # On its own thread: a text browser would keep the server from starting.
                self.assertEqual([call.kwargs["args"][0] for call in thread.call_args_list], opened)
                self.assertEqual(thread.return_value.start.call_count, len(opened))
                serve.assert_called_once()

    def test_server_host_can_be_configured_explicitly(self):
        env_args = server.parse_server_args([], environ={"SPRECHLY_HOST": "0.0.0.0", "PORT": "8011"})
        cli_args = server.parse_server_args(["--host", "127.0.0.2", "--port", "8022"], environ={})

        self.assertEqual(env_args.host, "0.0.0.0")
        self.assertEqual(env_args.port, 8011)
        self.assertEqual(cli_args.host, "127.0.0.2")
        self.assertEqual(cli_args.port, 8022)

    def test_thorsten_voice_options_can_be_configured(self):
        with mock.patch.dict(
            "os.environ",
            {
                "SPRECHLY_THORSTEN_VOICE_OPTIONS": "thorsten-medium,invalid",
                "SPRECHLY_THORSTEN_VOICE": "thorsten-high",
            },
        ):
            reloaded = importlib.reload(config)
        try:
            self.assertEqual(reloaded.THORSTEN_VOICE_OPTIONS, ["thorsten-medium"])
            self.assertEqual(reloaded.DEFAULT_THORSTEN_VOICE_NAME, "thorsten-medium")
        finally:
            importlib.reload(config)

    def test_thorsten_provider_defaults_to_app_data_paths(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            reloaded = importlib.reload(config)
        try:
            self.assertEqual(reloaded.THORSTEN_PIPER_BIN, str(reloaded.LOCAL_PROVIDERS_DIR / "bin" / "piper"))
            self.assertEqual(
                reloaded.THORSTEN_PIPER_MODEL_MEDIUM,
                str(reloaded.THORSTEN_MODELS_DIR / "de_DE-thorsten-medium.onnx"),
            )
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL, reloaded.THORSTEN_PIPER_MODEL_MEDIUM)
            self.assertEqual(reloaded.LIBRETRANSLATE_MODELS_DIR, reloaded.LOCAL_PROVIDERS_DIR / "libretranslate" / "packages")
            self.assertEqual(reloaded.DEFAULT_THORSTEN_VOICE_NAME, "thorsten-high")
            self.assertTrue(reloaded.LIBRETRANSLATE_MANAGED)
        finally:
            importlib.reload(config)

    def test_generic_thorsten_piper_model_overrides_quality_defaults(self):
        with mock.patch.dict(
            "os.environ",
            {"SPRECHLY_THORSTEN_PIPER_MODEL": "/models/thorsten.onnx"},
            clear=True,
        ):
            reloaded = importlib.reload(config)
        try:
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL, "/models/thorsten.onnx")
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL_LOW, "/models/thorsten.onnx")
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL_MEDIUM, "/models/thorsten.onnx")
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL_HIGH, "/models/thorsten.onnx")
        finally:
            importlib.reload(config)

    def test_per_quality_thorsten_piper_model_overrides_generic_model(self):
        with mock.patch.dict(
            "os.environ",
            {
                "SPRECHLY_THORSTEN_PIPER_MODEL": "/models/thorsten.onnx",
                "SPRECHLY_THORSTEN_PIPER_MODEL_HIGH": "/models/thorsten-high.onnx",
            },
            clear=True,
        ):
            reloaded = importlib.reload(config)
        try:
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL_MEDIUM, "/models/thorsten.onnx")
            self.assertEqual(reloaded.THORSTEN_PIPER_MODEL_HIGH, "/models/thorsten-high.onnx")
        finally:
            importlib.reload(config)


if __name__ == "__main__":
    unittest.main()
