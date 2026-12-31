Define a generic binary search tree `type Tree(a) { Leaf, Node(left: Tree(a), value: a, right: Tree(a)) }`.
Write `insert(t: Tree(Int), x: Int) -> Tree(Int)`, `to_list(t: Tree(a)) -> [a]` (in-order) and
`depth(t: Tree(a)) -> Int` (Leaf has depth 0). Insert 5, 3, 8, 1, 4, 9 in that order into an empty
tree, then print the in-order list and the depth, one per line.
