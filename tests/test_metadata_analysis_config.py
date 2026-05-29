"""Tests for metadata_analysis.config."""

from metadata_analysis.config import AnalysisConfig, default_config


class TestAnalysisConfig:
    """Tests for the AnalysisConfig dataclass."""

    def test_default_config_returns_instance(self) -> None:
        cfg = default_config()
        assert isinstance(cfg, AnalysisConfig)

    def test_default_suspicious_tools_non_empty(self) -> None:
        cfg = default_config()
        assert len(cfg.suspicious_tools) > 0

    def test_default_weights_contain_expected_keys(self) -> None:
        expected_keys = {
            "suspicious_tool",
            "no_metadata",
            "creator_mismatch",
            "producer_mismatch",
            "creator_producer_mismatch",
            "date_mismatch",
            "multiple_revisions",
            "time_gap",
        }
        cfg = default_config()
        assert expected_keys == set(cfg.weights.keys())

    def test_all_weights_are_positive(self) -> None:
        cfg = default_config()
        for key, weight in cfg.weights.items():
            assert weight > 0, f"Weight for '{key}' should be positive"

    def test_custom_config_overrides(self) -> None:
        cfg = AnalysisConfig(
            suspicious_tools=["custom_tool"],
            weights={"suspicious_tool": 100},
        )
        assert cfg.suspicious_tools == ["custom_tool"]
        assert cfg.weights == {"suspicious_tool": 100}

    def test_default_config_includes_photoshop(self) -> None:
        cfg = default_config()
        assert "photoshop" in cfg.suspicious_tools

    def test_default_config_includes_ghostscript(self) -> None:
        cfg = default_config()
        assert "ghostscript" in cfg.suspicious_tools

    def test_two_default_configs_are_independent(self) -> None:
        cfg1 = default_config()
        cfg2 = default_config()
        cfg1.suspicious_tools.append("new_tool")
        assert "new_tool" not in cfg2.suspicious_tools
