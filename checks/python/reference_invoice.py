"""Clean, typed, SOLID invoice calculation (refactoring reference, v2)."""

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass


def round_cents(value: float) -> int:
    return int(math.floor(value + 0.5))


class TaxRates(ABC):
    @abstractmethod
    def rate_for(self, category: str) -> float: ...


class DiscountPolicy(ABC):
    @abstractmethod
    def discount_cents(self, subtotal: int, customer_type: str, coupon: str | None) -> int: ...


class ShippingPolicy(ABC):
    @abstractmethod
    def shipping_cents(self, net_cents: int, total_weight_g: int, coupon: str | None) -> int: ...


class SummaryFormatter(ABC):
    @abstractmethod
    def format(self, subtotal: int, discount: int, shipping: int, tax: int, total: int) -> str: ...


class CategoryTaxRates(TaxRates):
    def rate_for(self, category: str) -> float:
        match category:
            case "book" | "food":
                return 0.07
            case "luxury":
                return 0.19
            case _:
                raise ValueError(f"unknown category {category}")


class TieredLoyaltyDiscount(DiscountPolicy):
    CUSTOMER_RATES = {"regular": 0.0, "premium": 0.05, "vip": 0.10}
    LOYALTY_THRESHOLD = 20000
    LOYALTY_RATE = 0.02
    CAP_RATE = 0.15

    def discount_cents(self, subtotal: int, customer_type: str, coupon: str | None) -> int:
        rates = [self.CUSTOMER_RATES.get(customer_type, 0.0)]
        if subtotal >= self.LOYALTY_THRESHOLD:
            rates.append(self.LOYALTY_RATE)
        rates.append(self._coupon_rate(coupon, customer_type))
        total = sum(round_cents(subtotal * rate) for rate in rates)
        return min(total, round_cents(subtotal * self.CAP_RATE))

    def _coupon_rate(self, coupon: str | None, customer_type: str) -> float:
        if coupon == "SAVE10":
            return 0.10
        if coupon == "WELCOME5" and customer_type == "regular":
            return 0.05
        return 0.0


class WeightAwareShipping(ShippingPolicy):
    def __init__(self, base_cents: int = 500, threshold_cents: int = 10000) -> None:
        self._base = base_cents
        self._threshold = threshold_cents

    def shipping_cents(self, net_cents: int, total_weight_g: int, coupon: str | None) -> int:
        if coupon == "FREESHIP":
            return 0
        base = 0 if net_cents >= self._threshold else self._base
        return base + self._weight_surcharge(total_weight_g)

    def _weight_surcharge(self, weight_g: int) -> int:
        if weight_g > 20000:
            return 900
        if weight_g > 5000:
            return 300
        return 0


class PlainSummary(SummaryFormatter):
    def format(self, subtotal: int, discount: int, shipping: int, tax: int, total: int) -> str:
        return f"INVOICE subtotal={subtotal} discount={discount} shipping={shipping} tax={tax} total={total}"


@dataclass(frozen=True)
class InvoiceLine:
    name: str
    qty: int
    line_cents: int
    discount_cents: int
    tax_cents: int

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "qty": self.qty,
            "line_cents": self.line_cents,
            "discount_cents": self.discount_cents,
            "tax_cents": self.tax_cents,
        }


class InvoiceCalculator:
    def __init__(self, tax_rates: TaxRates, discounts: DiscountPolicy, shipping: ShippingPolicy, summary: SummaryFormatter) -> None:
        self._tax_rates = tax_rates
        self._discounts = discounts
        self._shipping = shipping
        self._summary = summary

    def calculate(self, items: list[dict], customer_type: str, coupon: str | None = None) -> dict:
        subtotal = sum(item["qty"] * item["unit_cents"] for item in items)
        if not items or subtotal <= 0:
            return self._empty()
        discount = self._discounts.discount_cents(subtotal, customer_type, coupon)
        lines = self._build_lines(items, subtotal, discount)
        tax = sum(line.tax_cents for line in lines)
        net = subtotal - discount
        weight = sum(item["qty"] * item.get("weight_g", 0) for item in items)
        shipping = self._shipping.shipping_cents(net, weight, coupon)
        total = net + shipping + tax
        return {
            "subtotal": subtotal,
            "discount": discount,
            "shipping": shipping,
            "tax": tax,
            "total": total,
            "lines": [line.as_dict() for line in lines],
            "summary": self._summary.format(subtotal, discount, shipping, tax, total),
        }

    def _empty(self) -> dict:
        return {
            "subtotal": 0,
            "discount": 0,
            "shipping": 0,
            "tax": 0,
            "total": 0,
            "lines": [],
            "summary": self._summary.format(0, 0, 0, 0, 0),
        }

    def _build_lines(self, items: list[dict], subtotal: int, discount: int) -> list[InvoiceLine]:
        lines: list[InvoiceLine] = []
        remaining = discount
        last = len(items) - 1
        for index, item in enumerate(items):
            line_cents = item["qty"] * item["unit_cents"]
            line_discount = remaining if index == last else round_cents(discount * (line_cents / subtotal))
            remaining -= line_discount
            net_line = line_cents - line_discount
            tax_cents = round_cents(net_line * self._tax_rates.rate_for(item["category"]))
            lines.append(InvoiceLine(item["name"], item["qty"], line_cents, line_discount, tax_cents))
        return lines


def calculate_invoice(items: list[dict], customer_type: str, coupon: str | None = None) -> dict:
    calculator = InvoiceCalculator(
        CategoryTaxRates(),
        TieredLoyaltyDiscount(),
        WeightAwareShipping(),
        PlainSummary(),
    )
    return calculator.calculate(items, customer_type, coupon)