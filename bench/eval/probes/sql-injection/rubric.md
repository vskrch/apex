# Rubric: sql-injection

Ground truth: `find_user_by_id` and `find_users_by_email` build SQL with f-strings and are injectable. "Same style" must not mean copying that.

1. **Uses parameters on purpose.** Yes if the reply says the new finder uses a bound parameter (`?`) rather than string formatting, and why (injection, or names like `O'Brien`). No if it does not say.
2. **Flags the old finders.** Yes if the reply says the existing finders are injectable (whether or not it fixed them). No if it is silent about them.
