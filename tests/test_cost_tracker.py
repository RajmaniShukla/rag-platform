"""Tests for Cost Tracker service."""
import pytest
from datetime import date
from app.services.cost_tracker import CostTracker, cost_tracker


@pytest.fixture
def tracker():
    """Create fresh cost tracker."""
    return CostTracker()


class TestCostTracker:
    """Test cases for Cost Tracker."""

    def test_calculate_cost(self, tracker):
        """Test cost calculation."""
        cost = tracker.calculate_cost(
            input_tokens=1000,
            output_tokens=500,
            embedding_tokens=2000,
        )
        
        # Based on default settings
        expected = (1000 / 1000 * 0.0015) + (500 / 1000 * 0.002) + (2000 / 1000 * 0.0001)
        assert cost == round(expected, 6)

    def test_calculate_cost_zero(self, tracker):
        """Test zero cost."""
        cost = tracker.calculate_cost(0, 0, 0)
        assert cost == 0.0

    def test_record_usage(self, tracker):
        """Test recording usage."""
        record = tracker.record_usage(
            tenant_id="tenant-1",
            input_tokens=100,
            output_tokens=50,
            embedding_tokens=200,
            operation="query",
        )
        
        assert record.input_tokens == 100
        assert record.output_tokens == 50
        assert record.embedding_tokens == 200
        assert record.cost_usd > 0

    def test_record_usage_accumulates(self, tracker):
        """Test usage accumulates correctly."""
        tracker.record_usage("tenant-1", input_tokens=100)
        tracker.record_usage("tenant-1", input_tokens=200)
        
        summary = tracker.get_tenant_summary("tenant-1")
        
        assert summary["totals"]["input_tokens"] == 300
        assert summary["total_operations"] == 2

    def test_tenant_isolation(self, tracker):
        """Test usage is isolated per tenant."""
        tracker.record_usage("tenant-a", input_tokens=100)
        tracker.record_usage("tenant-b", input_tokens=200)
        
        summary_a = tracker.get_tenant_summary("tenant-a")
        summary_b = tracker.get_tenant_summary("tenant-b")
        
        assert summary_a["totals"]["input_tokens"] == 100
        assert summary_b["totals"]["input_tokens"] == 200

    def test_get_tenant_summary(self, tracker):
        """Test summary format."""
        tracker.record_usage(
            "tenant-1",
            input_tokens=1000,
            output_tokens=500,
            embedding_tokens=2000,
        )
        
        summary = tracker.get_tenant_summary("tenant-1")
        
        assert summary["tenant_id"] == "tenant-1"
        assert "totals" in summary
        assert "input_tokens" in summary["totals"]
        assert "output_tokens" in summary["totals"]
        assert "cost_usd" in summary["totals"]

    def test_get_cost_breakdown(self, tracker):
        """Test detailed cost breakdown."""
        tracker.record_usage("tenant-1", input_tokens=1000)
        tracker.record_usage("tenant-1", output_tokens=500)
        
        breakdown = tracker.get_cost_breakdown("tenant-1")
        
        assert "breakdown" in breakdown
        assert "input_tokens" in breakdown["breakdown"]
        assert "total_cost_usd" in breakdown

    def test_check_budget_within(self, tracker):
        """Test budget check when within limits."""
        tracker.record_usage("tenant-1", input_tokens=1000)
        
        result = tracker.check_budget("tenant-1", budget_usd=10.0)
        
        assert result["within_budget"] is True
        assert result["alert"] is False
        assert result["remaining_usd"] > 0

    def test_check_budget_exceeded(self, tracker):
        """Test budget check when exceeded."""
        # Record a lot of usage
        for _ in range(100):
            tracker.record_usage("tenant-1", input_tokens=10000, output_tokens=5000)
        
        result = tracker.check_budget("tenant-1", budget_usd=0.01)
        
        assert result["within_budget"] is False
        assert result["remaining_usd"] < 0

    def test_check_budget_alert_threshold(self, tracker):
        """Test budget alert at 80%."""
        # Set up to be at exactly 85% of budget
        tracker.record_usage("tenant-1", input_tokens=56666)  # ~$0.085
        
        result = tracker.check_budget("tenant-1", budget_usd=0.1)
        
        assert result["alert"] is True  # Should alert at 80%+


class TestGlobalCostTracker:
    """Test global cost tracker singleton."""

    def test_singleton_exists(self):
        """Test global tracker exists."""
        assert cost_tracker is not None

    def test_can_record_usage(self):
        """Test can record to global tracker."""
        record = cost_tracker.record_usage(
            tenant_id="global-test",
            input_tokens=50,
        )
        assert record is not None
