# Technical scope

An iterable can supply an iterator through iter(). An iterator yields successive values through next() and raises StopIteration after exhaustion. Iterating a list twice usually obtains two new iterators, while reusing an exhausted iterator does not restart it.
