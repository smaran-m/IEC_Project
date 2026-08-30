import ast
import importlib.util
import io
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "krita_plugin" / "krita_mcp_bridge" / "tool_schemas.py"
BRIDGE_PATH = ROOT / "krita_plugin" / "krita_mcp_bridge" / "krita_mcp_bridge.py"
BUILD_PATH = ROOT / "build_plugin_zip.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ToolCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas = load_module("tool_schemas_for_test", SCHEMA_PATH)
        bridge_tree = ast.parse(BRIDGE_PATH.read_text(encoding="utf-8"))
        cls.handlers = {
            node.name.removeprefix("cmd_")
            for node in ast.walk(bridge_tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("cmd_")
        }

    def test_tool_names_are_unique(self):
        names = [tool["name"] for tool in self.schemas.TOOL_DEFS]
        self.assertEqual(len(names), len(set(names)))

    def test_tool_definitions_have_required_fields(self):
        for tool in self.schemas.TOOL_DEFS:
            with self.subTest(tool=tool.get("name")):
                self.assertIsInstance(tool.get("name"), str)
                self.assertIsInstance(tool.get("description"), str)
                self.assertEqual(tool.get("input_schema", {}).get("type"), "object")

    def test_each_tool_maps_to_a_command_handler(self):
        for tool in self.schemas.TOOL_DEFS:
            command = tool.get("command", tool["name"])
            with self.subTest(tool=tool["name"], command=command):
                self.assertIn(command, self.handlers)

    def test_tool_argument_mapping(self):
        tool_name = next(
            tool["name"] for tool in self.schemas.TOOL_DEFS if tool.get("arg_map")
        )
        tool = self.schemas.TOOLS_BY_NAME[tool_name]
        public_name, tcp_name = next(iter(tool["arg_map"].items()))
        command, arguments = self.schemas.tool_command_and_args(
            tool_name, {public_name: "value", "unchanged": 1}
        )
        self.assertEqual(command, tool.get("command", tool_name))
        self.assertEqual(arguments[tcp_name], "value")
        self.assertEqual(arguments["unchanged"], 1)


class PluginArchiveTest(unittest.TestCase):
    def test_archive_contains_krita_plugin_layout(self):
        builder = load_module("build_plugin_zip_for_test", BUILD_PATH)
        with tempfile.TemporaryDirectory() as temp_dir:
            builder.OUTPUT_ZIP = str(Path(temp_dir) / "krita_mcp_bridge.zip")
            with redirect_stdout(io.StringIO()):
                builder.build()
            with zipfile.ZipFile(builder.OUTPUT_ZIP) as archive:
                names = set(archive.namelist())

        self.assertIn("krita_mcp_bridge.desktop", names)
        self.assertIn("krita_mcp_bridge/", names)
        self.assertIn("krita_mcp_bridge/__init__.py", names)
        self.assertIn("krita_mcp_bridge/krita_mcp_bridge.py", names)
        self.assertIn("krita_mcp_bridge/tool_schemas.py", names)


if __name__ == "__main__":
    unittest.main()
