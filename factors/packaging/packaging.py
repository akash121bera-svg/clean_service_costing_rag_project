def calculate_packaging_cost(row):

    return (
        row["pouch_rate_per_unit"]
        + row["label_rate_per_unit"]
        + row["carton_rate_per_unit"]
    )
