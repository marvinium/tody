Define a record type `Account` with fields `owner: String`, `balance: Int` and `ops: Int`.
Write `deposit(a: Account, amount: Int) -> Account` and
`withdraw(a: Account, amount: Int) -> Result(Account, String)`; both increment `ops`
and must use the record update syntax. Withdrawing more than the balance returns
`Err("insufficient funds")`. Starting from owner "kim" with balance 100 and ops 0:
deposit 50, then withdraw 30, then try to withdraw 500. Print the outcome as shown.
