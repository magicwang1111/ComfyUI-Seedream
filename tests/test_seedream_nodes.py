import base64
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import torch
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
COMFY_ROOT = ROOT.parents[1]
sys.path.insert(0, str(COMFY_ROOT))
sys.path.insert(0, str(ROOT))

import seedream_nodes


def png_base64(color):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 3), color=color).save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


class PayloadTests(unittest.TestCase):
    def test_config_uses_standard_local_filename(self):
        self.assertEqual(seedream_nodes.CONFIG_PATH.name, "config.local.json")

    def test_example_workflows_match_registered_nodes_and_links(self):
        expected_generators = {
            "01_seedream_5_pro_text_to_image.json": ("ComfyUI-Seedream 5.0 Pro", 3),
            "02_seedream_5_flash_text_to_image.json": ("ComfyUI-Seedream 5.0 Flash", 3),
        }
        for filename, (generator_type, widget_count) in expected_generators.items():
            with self.subTest(filename=filename):
                workflow = json.loads((ROOT / "examples" / filename).read_text(encoding="utf-8"))
                self.assertEqual(workflow["version"], 0.4)
                self.assertEqual(workflow["links"], [[1, 1, 0, 2, 0, "IMAGE"]])
                self.assertEqual(workflow["nodes"][0]["type"], generator_type)
                self.assertEqual(len(workflow["nodes"][0]["widgets_values"]), widget_count)
                self.assertEqual(workflow["nodes"][1]["type"], "ComfyUI-Seedream Save Image")
                self.assertIn(generator_type, seedream_nodes.NODE_CLASS_MAPPINGS)
                self.assertIn(workflow["nodes"][1]["type"], seedream_nodes.NODE_CLASS_MAPPINGS)

    def test_all_nodes_are_registered(self):
        self.assertEqual(
            set(seedream_nodes.NODE_CLASS_MAPPINGS),
            {
                "ComfyUI-Seedream 5.5",
                "ComfyUI-Seedream 5.0 Pro",
                "ComfyUI-Seedream 5.0 Flash",
                "ComfyUI-Seedream 5.0 Lite",
                "ComfyUI-Seedream Save Image",
            },
        )

    def test_pro_payload_has_no_lite_only_fields(self):
        payload = seedream_nodes.build_payload(
            seedream_nodes.PRO_MODEL,
            "test",
            "2K",
            "png",
        )
        self.assertEqual(payload["model"], "doubao-seedream-5-0-pro-260628")
        self.assertEqual(payload["size"], "2K")
        self.assertEqual(payload["response_format"], "b64_json")
        self.assertIs(payload["watermark"], False)
        self.assertNotIn("optimize_prompt_options", payload)
        self.assertNotIn("sequential_image_generation", payload)

    def test_pro_forces_standard_prompt_optimization(self):
        with (
            mock.patch.object(
                seedream_nodes,
                "load_config",
                return_value={"pro_model": seedream_nodes.PRO_MODEL},
            ),
            mock.patch.object(seedream_nodes, "request_images", return_value="image") as request,
        ):
            result = seedream_nodes.Seedream50ProNode().generate("test", "2K", "png")
        self.assertEqual(result, ("image",))
        payload = request.call_args.args[0]
        self.assertEqual(payload["optimize_prompt_options"], {"mode": "standard"})

    def test_flash_and_legacy_lite_submit_current_single_image_payload(self):
        for node in [seedream_nodes.Seedream50FlashNode(), seedream_nodes.Seedream50LiteNode()]:
            with (
                self.subTest(node=type(node).__name__),
                mock.patch.object(seedream_nodes, "load_config", return_value={}),
                mock.patch.object(seedream_nodes, "request_images", return_value="image") as request,
            ):
                args = ("test", "1.5K", "jpeg")
                if isinstance(node, seedream_nodes.Seedream50LiteNode):
                    args += ("disabled", 1, False)
                self.assertEqual(node.generate(*args), ("image",))
                payload = request.call_args.args[0]
                self.assertEqual(payload["model"], "doubao-seedream-5-0-flash-260915")
                self.assertEqual(payload["size"], "1.5K")
                self.assertNotIn("sequential_image_generation", payload)
                self.assertNotIn("sequential_image_generation_options", payload)
                self.assertNotIn("tools", payload)

    def test_legacy_group_and_web_search_fail_before_sending_request(self):
        for mode, web_search in [("auto", False), ("disabled", True)]:
            with mock.patch.object(seedream_nodes, "request_images") as request:
                with self.assertRaisesRegex(ValueError, "Set sequential_mode=disabled"):
                    seedream_nodes.Seedream50LiteNode().generate("test", "2K", "png", mode, 4, web_search)
                request.assert_not_called()

    def test_old_config_models_migrate_without_changing_credentials_or_custom_endpoints(self):
        for pro, lite, expected_pro, expected_flash in [
            ("doubao-seedream-5-0-260128", "doubao-seedream-5-0-lite-260128", seedream_nodes.PRO_MODEL, seedream_nodes.FLASH_MODEL),
            ("ep-custom-pro", "ep-custom-lite", "ep-custom-pro", "ep-custom-lite"),
        ]:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.local.json"
                original = json.dumps({"api_key": "test-key", "pro_model": pro, "lite_model": lite})
                path.write_text(original, encoding="utf-8")
                with mock.patch.object(seedream_nodes, "CONFIG_PATH", path):
                    config = seedream_nodes.load_config()
                self.assertEqual(config["api_key"], "test-key")
                self.assertEqual(config["pro_model"], expected_pro)
                self.assertEqual(config["flash_model"], expected_flash)
                self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_current_size_presets_and_explicit_dimensions_are_normalized(self):
        self.assertEqual(seedream_nodes.normalize_size("1k"), "1K")
        self.assertEqual(seedream_nodes.normalize_size("1.5k"), "1.5K")
        self.assertEqual(seedream_nodes.normalize_size("2K"), "2K")
        self.assertEqual(seedream_nodes.normalize_size("2048X3072"), "2048x3072")

    def test_legacy_pro_size_is_rejected_before_api_request(self):
        for size in ["3K", "4K"]:
            with self.assertRaisesRegex(ValueError, "Update old 3K/4K workflows"):
                seedream_nodes.normalize_size(size)

    def test_pro_frontend_uses_current_api_size_presets(self):
        required = seedream_nodes.Seedream50ProNode.INPUT_TYPES()["required"]
        size_options = required["size"][0]
        self.assertEqual(size_options, ["1K", "1.5K", "2K"])
        self.assertNotIn("optimize_mode", required)

    def test_watermark_control_is_hidden_from_both_nodes(self):
        pro_inputs = seedream_nodes.Seedream50ProNode.INPUT_TYPES()["required"]
        lite_inputs = seedream_nodes.Seedream50LiteNode.INPUT_TYPES()["required"]
        self.assertNotIn("watermark", pro_inputs)
        self.assertNotIn("watermark", lite_inputs)

    def test_reference_batch_becomes_data_urls(self):
        images = torch.zeros((2, 3, 4, 3), dtype=torch.float32)
        urls = seedream_nodes.image_batch_to_data_urls(images, limit=2)
        self.assertEqual(len(urls), 2)
        self.assertTrue(all(url.startswith("data:image/png;base64,") for url in urls))

    def test_decodes_multiple_images_to_batch(self):
        result = seedream_nodes.decode_response_images(
            {"data": [{"b64_json": png_base64("red")}, {"b64_json": png_base64("blue")}]}
        )
        self.assertEqual(tuple(result.shape), (2, 3, 4, 3))

    def test_top_level_api_error_is_preserved(self):
        with self.assertRaisesRegex(ValueError, "ContentPolicy: blocked"):
            seedream_nodes.decode_response_images(
                {"error": {"code": "ContentPolicy", "message": "blocked"}}
            )

    def test_save_node_uses_seedream_timestamp_prefix(self):
        node = object.__new__(seedream_nodes.SeedreamSaveImageNode)
        images = torch.zeros((1, 2, 2, 3), dtype=torch.float32)
        with mock.patch.object(seedream_nodes.SaveImage, "save_images", return_value={}) as save:
            node.save_images(images)
        prefix = save.call_args.kwargs["filename_prefix"]
        self.assertRegex(prefix, r"^seedream_\d{8}_\d{6}$")


if __name__ == "__main__":
    unittest.main()
