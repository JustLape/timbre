"""Find songs that sound like a given song and say why.

    cli -> app -> domain
            |
          ports <- adapters

`cli` reads the arguments, creates the adapter and prints the results. `app` runs the search step by
step. `domain` calculates. `ports` says what a song catalog must be able to do; `adapters` are the
catalogs that can do it.
"""
