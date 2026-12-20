import unittest

from service import ralfi_orchestrator


class ToolCallParsingTests(unittest.TestCase):
    def test_parses_xml_style_tool_call(self):
        parsed = ralfi_orchestrator._parse_tool_call(
            '<tool_call>{"name":"list_mcp_tool_profiles","arguments":{}}</tool_call>'
        )
        self.assertEqual(parsed, ("list_mcp_tool_profiles", {}))

    def test_parses_fenced_json_tool_call_from_local_model(self):
        parsed = ralfi_orchestrator._parse_tool_call(
            '```json\n{"name":"list_mcp_tool_profiles","arguments":{}}\n```'
        )
        self.assertEqual(parsed, ("list_mcp_tool_profiles", {}))

    def test_rejects_non_tool_json(self):
        self.assertIsNone(ralfi_orchestrator._parse_tool_call('{"hello":"world"}'))

    def test_bare_tool_name_only_allowed_when_in_catalog(self):
        allowed = {"get_notion_status", "brightdata_status"}
        self.assertEqual(
            ralfi_orchestrator._parse_tool_call("`get_notion_status`", allowed),
            ("get_notion_status", {}),
        )
        self.assertIsNone(
            ralfi_orchestrator._parse_tool_call("list_mcp_tool_profiles", allowed)
        )
        self.assertIsNone(ralfi_orchestrator._parse_tool_call("get_notion_status"))


if __name__ == "__main__":
    unittest.main()
