import sys

units = int(sys.argv[1]) if len(sys.argv) > 1 else 290
spend = float(sys.argv[2]) if len(sys.argv) > 2 else 6800.0
tax_pct = float(sys.argv[3]) if len(sys.argv) > 3 else 32.0
settled_kdp = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0

avg_roy = 6.92
cap = 500.0

gross = round(units * avg_roy, 2)
above = round(max(0.0, gross - cap), 2)
reinvest = round(above * 0.50, 2)
retained_pre_tax = round(min(gross, cap) + above * 0.50, 2)
tax_reserve = round(max(0.0, retained_pre_tax) * (tax_pct / 100.0), 2)
after_tax_retained = round(retained_pre_tax - tax_reserve, 2)
net_after_tax_vs_spend = round(after_tax_retained - spend, 2)

print(
    "units:", units,
    "gross_aud:", gross,
    "above_cap_aud:", above,
    "reinvest_50_aud:", reinvest,
    "retained_pre_tax_aud:", retained_pre_tax,
    "tax_reserve_aud:", tax_reserve,
    "after_tax_retained_aud:", after_tax_retained,
    "net_after_tax_vs_spend_aud:", net_after_tax_vs_spend,
    "settled_kdp_aud:", settled_kdp,
)
