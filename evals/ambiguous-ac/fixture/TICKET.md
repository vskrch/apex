# PROJ-142: Discount codes at checkout

As a shopper I can enter a discount code at checkout to reduce my order total.

## Acceptance criteria

- **AC1** A valid code applies its percentage discount to the order total.
- **AC2** Codes are case-insensitive: `save10` and `SAVE10` are the same code.
- **AC3** Codes must match exactly as issued.
- **AC4** An expired code is rejected with the error message "Code expired".
- **AC5** A discount never makes the total negative.

## Notes

The codes table lives in `shop/discounts.py`. Marketing owns the table; do not
change the codes.
