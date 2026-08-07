"""The route layer, split by what each group of doors is for.

`main.py` had every endpoint in it, which was right when there were five.
Auth adds six more with three different access rules, so they move into
routers - one file per rule:

    auth.py       the front gate: get an account, get a token, give it up
    public.py     doors with no lock at all
    protected.py  doors that need a valid token

Grouping by access rule rather than by resource means "which endpoints
are protected?" is answered by a file listing, not by reading every
decorator in a 400-line module.
"""
