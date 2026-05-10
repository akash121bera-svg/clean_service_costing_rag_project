def calculate_quality_cost(row, quantity):

    return (
        row["inspection_cost_per_shipment"]
        + row["audit_cost_per_shipment"]
        + row["documentation_cost_per_shipment"]
    ) / quantity
