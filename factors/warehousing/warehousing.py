def calculate_warehousing_cost(row, quantity):

    return (
        row["warehouse_rent_period"]
        + row["insurance_cost_period"]
        + row["inventory_handling_cost_period"]
    ) / quantity
