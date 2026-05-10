def get_shipment_category(df, quantity):

    matched = df[
        (df["min_qty"] <= quantity)
        &
        (df["max_qty"] >= quantity)
    ]

    if matched.empty:

        raise ValueError(
            f"No shipment category found for quantity {quantity}"
        )

    return matched.iloc[0]
