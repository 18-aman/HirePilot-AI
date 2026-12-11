# Technical scope

A left join retains unmatched rows from its left input and sets right-side columns to NULL. Restricting the right-side table in ON changes which rows match. A later WHERE predicate that rejects NULL can remove those unmatched left rows.
