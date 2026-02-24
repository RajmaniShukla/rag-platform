"""Cost tracking service for token usage and billing."""
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, date
from collections import defaultdict
from app.core.config import settings
import structlog

logger = structlog.get_logger()


@dataclass
class UsageRecord:
    """Single usage record."""
    timestamp: datetime
    input_tokens: int
    output_tokens: int
    embedding_tokens: int
    operation: str  # query, embed, chat
    cost_usd: float


@dataclass
class TenantUsage:
    """Aggregated usage for a tenant."""
    tenant_id: str
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_embedding_tokens: int = 0
    total_cost_usd: float = 0.0
    records: list = field(default_factory=list)
    daily_usage: Dict[str, Dict] = field(default_factory=lambda: defaultdict(lambda: {
        "input_tokens": 0,
        "output_tokens": 0,
        "embedding_tokens": 0,
        "cost_usd": 0.0,
        "operations": 0,
    }))


class CostTracker:
    """Service for tracking API costs per tenant."""
    
    def __init__(self):
        self._usage: Dict[str, TenantUsage] = {}
    
    def _get_tenant_usage(self, tenant_id: str) -> TenantUsage:
        """Get or create tenant usage record."""
        if tenant_id not in self._usage:
            self._usage[tenant_id] = TenantUsage(tenant_id=tenant_id)
        return self._usage[tenant_id]
    
    def calculate_cost(
        self,
        input_tokens: int = 0,
        output_tokens: int = 0,
        embedding_tokens: int = 0,
    ) -> float:
        """Calculate cost in USD for token usage."""
        input_cost = (input_tokens / 1000) * settings.cost_per_1k_input_tokens
        output_cost = (output_tokens / 1000) * settings.cost_per_1k_output_tokens
        embedding_cost = (embedding_tokens / 1000) * settings.cost_per_1k_embedding_tokens
        return round(input_cost + output_cost + embedding_cost, 6)
    
    def record_usage(
        self,
        tenant_id: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        embedding_tokens: int = 0,
        operation: str = "query",
    ) -> UsageRecord:
        """Record token usage for a tenant."""
        cost = self.calculate_cost(input_tokens, output_tokens, embedding_tokens)
        
        record = UsageRecord(
            timestamp=datetime.utcnow(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            embedding_tokens=embedding_tokens,
            operation=operation,
            cost_usd=cost,
        )
        
        # Update tenant totals
        usage = self._get_tenant_usage(tenant_id)
        usage.total_input_tokens += input_tokens
        usage.total_output_tokens += output_tokens
        usage.total_embedding_tokens += embedding_tokens
        usage.total_cost_usd += cost
        usage.records.append(record)
        
        # Update daily usage
        today = date.today().isoformat()
        usage.daily_usage[today]["input_tokens"] += input_tokens
        usage.daily_usage[today]["output_tokens"] += output_tokens
        usage.daily_usage[today]["embedding_tokens"] += embedding_tokens
        usage.daily_usage[today]["cost_usd"] += cost
        usage.daily_usage[today]["operations"] += 1
        
        logger.info(
            "Usage recorded",
            tenant_id=tenant_id,
            operation=operation,
            cost_usd=cost,
        )
        
        return record
    
    def get_tenant_summary(self, tenant_id: str) -> Dict[str, Any]:
        """Get usage summary for a tenant."""
        usage = self._get_tenant_usage(tenant_id)
        
        return {
            "tenant_id": tenant_id,
            "totals": {
                "input_tokens": usage.total_input_tokens,
                "output_tokens": usage.total_output_tokens,
                "embedding_tokens": usage.total_embedding_tokens,
                "cost_usd": round(usage.total_cost_usd, 4),
            },
            "total_operations": len(usage.records),
        }
    
    def get_cost_breakdown(
        self,
        tenant_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Get detailed cost breakdown for a tenant."""
        usage = self._get_tenant_usage(tenant_id)
        
        # Filter by date range if provided
        daily_data = {}
        for day, data in usage.daily_usage.items():
            day_date = date.fromisoformat(day)
            if start_date and day_date < start_date:
                continue
            if end_date and day_date > end_date:
                continue
            daily_data[day] = data
        
        total_cost = sum(d["cost_usd"] for d in daily_data.values())
        total_ops = sum(d["operations"] for d in daily_data.values())
        
        return {
            "tenant_id": tenant_id,
            "period": {
                "start": start_date.isoformat() if start_date else "all_time",
                "end": end_date.isoformat() if end_date else "now",
            },
            "breakdown": {
                "input_tokens": {
                    "count": sum(d["input_tokens"] for d in daily_data.values()),
                    "cost_usd": round(sum(d["input_tokens"] for d in daily_data.values()) / 1000 * settings.cost_per_1k_input_tokens, 4),
                },
                "output_tokens": {
                    "count": sum(d["output_tokens"] for d in daily_data.values()),
                    "cost_usd": round(sum(d["output_tokens"] for d in daily_data.values()) / 1000 * settings.cost_per_1k_output_tokens, 4),
                },
                "embedding_tokens": {
                    "count": sum(d["embedding_tokens"] for d in daily_data.values()),
                    "cost_usd": round(sum(d["embedding_tokens"] for d in daily_data.values()) / 1000 * settings.cost_per_1k_embedding_tokens, 4),
                },
            },
            "daily": daily_data,
            "total_cost_usd": round(total_cost, 4),
            "total_operations": total_ops,
        }
    
    def check_budget(
        self,
        tenant_id: str,
        budget_usd: float,
    ) -> Dict[str, Any]:
        """Check if tenant is within budget."""
        usage = self._get_tenant_usage(tenant_id)
        
        remaining = budget_usd - usage.total_cost_usd
        percentage_used = (usage.total_cost_usd / budget_usd * 100) if budget_usd > 0 else 0
        
        return {
            "tenant_id": tenant_id,
            "budget_usd": budget_usd,
            "used_usd": round(usage.total_cost_usd, 4),
            "remaining_usd": round(remaining, 4),
            "percentage_used": round(percentage_used, 2),
            "within_budget": remaining > 0,
            "alert": percentage_used >= 80,
        }


# Singleton instance
cost_tracker = CostTracker()
