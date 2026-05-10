from engine.vendor_loader import load_vendor_rate_card
from engine.costing_engine import calculate_total_cost

quantity = 350

df = load_vendor_rate_card(
    "data/csv/sample_vendor.csv"
)

row = df.iloc[0]

total_cost = calculate_total_cost(
    row,
    quantity
)

print("Total Service Cost:", total_cost)
