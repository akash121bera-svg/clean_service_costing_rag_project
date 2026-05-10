def calculate_sterilization_cost(row):

    return (
        row["sterilization_batch_cost"]
        + row["validation_cost"]
    ) / row["units_per_batch"]
