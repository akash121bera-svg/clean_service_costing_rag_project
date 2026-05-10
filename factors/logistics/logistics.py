def calculate_logistics_cost(row, quantity):

    return (
        row["transport_cost_per_shipment"]
        + row["handling_cost_per_shipment"]
        + row["distributor_fee_per_shipment"]
    ) / quantity
