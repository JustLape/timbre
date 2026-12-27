"""The command line: reads arguments and prints results. Nothing is calculated here.

The texts are Lithuanian, because users read them. Those of the other modules are in
`domain/messages.py`.

This is the only module that knows which repository is used: `main` creates it. `_print_skipped` is
needed only for the JSON file, because only a file can contain damaged songs.

Exit codes: 0 success, 1 wrong request or catalog, 2 wrong arguments.
"""

import argparse
import io
import json
import sys
from collections.abc import Sequence

from .adapters.json_catalog import JsonCatalogRepository
from .app.search_service import SearchService
from .domain.constants import DEFAULT_ARTIST_LIMIT, DEFAULT_LIMIT, POOL_SIZE
from .domain.errors import ErrorCode, TimbreError
from .domain.models import FilterSpec, SearchResult, Track
from .domain.scoring import DEFAULT_WEIGHTS

# Names of the filters as the user sees them.
FILTER_NAMES = {"bpm": "tempas", "instrumental": "instrumentinės", "key": "tonacija"}

SHOWN_SKIPPED_SONGS = 10  # a longer list would push the results off the screen


def _use_utf8_output() -> None:
    """Without this, printing a Lithuanian letter crashes in many Windows consoles."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def parse_weights(text: str) -> dict[str, float]:
    """Turn "vector=0.7,tempo=0.1" into {"vector": 0.7, "tempo": 0.1}.

    Weights have names, so a new criterion changes nothing here.
    """
    weights: dict[str, float] = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise TimbreError(
                ErrorCode.INVALID_WEIGHT,
                f"netinkamas svorio įrašas {part!r}; formatas: vardas=skaičius",
            )
        name, value = (side.strip() for side in part.split("=", 1))
        if name in weights:
            raise TimbreError(ErrorCode.INVALID_WEIGHT, f"svoris {name!r} nurodytas du kartus")
        try:
            weights[name] = float(value)
        except ValueError:
            raise TimbreError(
                ErrorCode.INVALID_WEIGHT, f"svoris {name!r} nėra skaičius: {value!r}"
            ) from None
    if not weights:
        raise TimbreError(ErrorCode.INVALID_WEIGHT, "svorių sąrašas tuščias")
    return weights


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m timbre",
        description="Timbre — panašiai skambančių dainų paieška pagal dainos garsą.",
        allow_abbrev=False,  # "--r" must not be guessed as "--remove"
    )
    # Exactly one of the two: the owner of a song knows its id, a visitor knows only the title.
    song = parser.add_mutually_exclusive_group(required=True)
    song.add_argument("--song-id", help="užklausos dainos id")
    song.add_argument("--title", help="užklausos dainos pavadinimas")
    parser.add_argument("--artist", default=None, help="atlikėjas, tikslinantis --title")
    parser.add_argument(
        "--tenant", required=True, help="kliento id, pvz. t-77; bendras katalogas — bendras"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"rezultatų kiekis (numatyta {DEFAULT_LIMIT})",
    )
    parser.add_argument(
        "--artist-limit",
        type=int,
        default=DEFAULT_ARTIST_LIMIT,
        help=f"dainų iš to paties atlikėjo (numatyta {DEFAULT_ARTIST_LIMIT})",
    )
    parser.add_argument("--bpm-min", type=float, default=None, help="tempo filtro apatinė riba")
    parser.add_argument("--bpm-max", type=float, default=None, help="tempo filtro viršutinė riba")
    parser.add_argument("--key", default=None, help="tik šios tonacijos dainos, pvz. 8A")
    parser.add_argument(
        "--instrumental-only", action="store_true", help="tik instrumentinės dainos"
    )
    parser.add_argument(
        "--weights", default=None, help="svoriai vardais, pvz. vector=0.7,tempo=0.1"
    )
    parser.add_argument(
        "--catalog", default=None, help="katalogo failas (numatyta data/catalog.json)"
    )
    parser.add_argument("--json", action="store_true", help="išvestis I etapo dokumento JSON forma")
    parser.add_argument(
        "--remove",
        action="store_true",
        help="pašalinti savo įkeltą dainą (bendro katalogo – negalima)",
    )
    return parser


def format_table(result: SearchResult) -> str:
    """The results as a table for a person."""
    lines = [
        f"{'#':>2}  {'Daina':24s} {'Atlikėjas':18s} {'Balas':>6s} {'BPM':>6s} {'Ton.':>5s}  Kodėl",
        "-" * 110,
    ]
    for position, item in enumerate(result.items, start=1):
        features = item.track.features
        lines.append(
            f"{position:>2}. {item.track.title[:24]:24s} "
            f"{item.track.artist[:18]:18s} "
            f"{item.total_score:6.3f} "
            f"{features.bpm:6.1f} "
            f"{(features.key or '-'):>5s}  "
            f"{'; '.join(item.explanations)}"
        )
    if not result.items:
        lines.append("    (nė vienos dainos neatitiko užklausos)")

    if result.is_partial:
        name = _blamed_filter(result)
        if name is not None:
            lines.append(f"\nRezultatų mažiau nei prašyta; labiausiai apribojo filtras: {name}")
        else:
            lines.append(
                f"\nRezultatų mažiau nei prašyta, bet ne dėl filtrų: lyginama iki {POOL_SIZE} "
                "panašiausių dainų, o dublikatai ir to paties atlikėjo dainos atmetamos"
            )
    # No rule rejected the songs of the last number: they are beyond the requested limit.
    lines.append(
        f"\nPašalinta: dublikatų {result.removal_counts.get('duplicates', 0)}, "
        f"pagal atlikėjo limitą {result.removal_counts.get('artist_limit', 0)}; "
        f"neįtilpo į prašytą kiekį {result.removal_counts.get('diversity', 0)}"
    )
    return "\n".join(lines)


def _blamed_filter(result: SearchResult) -> str | None:
    name = result.most_restricting_filter
    return None if name is None else FILTER_NAMES.get(name, name)


def format_json(result: SearchResult) -> str:
    """The results in the JSON form of the stage I document.

    One key more only if songs are missing: which filter to loosen.
    """
    payload: dict[str, object] = {
        "rezultatai": [
            {
                "daina": item.track.title,
                "atlikėjas": item.track.artist,
                "balas": round(item.total_score, 3),
                "tempas": item.track.features.bpm,
                "tonacija": item.track.features.key,
                "kodėl": item.explanations,
            }
            for item in result.items
        ],
        "dalinis_rezultatas": result.is_partial,
    }
    if result.is_partial:
        payload["labiausiai_ribojes_filtras"] = _blamed_filter(result)
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _print_skipped(repo: JsonCatalogRepository, tenant_id: str) -> None:
    """Name the songs that could not be used, before somebody looks for them in vain."""
    songs = repo.skipped_for(tenant_id)
    if songs:
        print(f"Pastaba: praleista dainų, kurių duomenys netinkami: {len(songs)}", file=sys.stderr)
        for song in songs[:SHOWN_SKIPPED_SONGS]:
            print(f"  {song.song_id} – {song.reason}", file=sys.stderr)
        if len(songs) > SHOWN_SKIPPED_SONGS:
            print(f"  … ir dar {len(songs) - SHOWN_SKIPPED_SONGS}", file=sys.stderr)
    if repo.skipped_without_owner:
        print(
            f"Pastaba: praleista dainų, kurių savininkas nenurodytas: {repo.skipped_without_owner}",
            file=sys.stderr,
        )


def _songs_to_choose(title: str, found: Sequence[Track]) -> str:
    lines = [f"Pagal „{title}“ rasta {len(found)} dainos. Nurodyk vieną su --song-id:"]
    lines += [f"  {track.song_id}  {track.title} — {track.artist}" for track in found]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    # Without these checks the argument would be ignored, and the user would think it worked.
    if args.artist is not None and args.title is None:
        parser.error("--artist tinka tik kartu su --title")
    if args.remove and args.json:
        parser.error("--json tinka tik paieškai, o --remove šalina dainą")

    try:
        weights = DEFAULT_WEIGHTS if args.weights is None else parse_weights(args.weights)
        repo = JsonCatalogRepository(args.catalog)
        service = SearchService(repo)

        _print_skipped(repo, args.tenant)

        # Turn a title into an id first, so that the rest works with ids only.
        song_id = args.song_id
        if song_id is None:
            found = service.find_songs(tenant_id=args.tenant, title=args.title, artist=args.artist)
            if len(found) > 1:
                raise TimbreError(ErrorCode.SEVERAL_TRACKS, _songs_to_choose(args.title, found))
            song_id = found[0].song_id

        if args.remove:
            service.remove(tenant_id=args.tenant, song_id=song_id)
            print(f"Daina {song_id} pašalinta iš kliento {args.tenant} katalogo.")
            return 0

        result = service.search(
            tenant_id=args.tenant,
            song_id=song_id,
            filters=FilterSpec(
                bpm_min=args.bpm_min,
                bpm_max=args.bpm_max,
                instrumental_only=args.instrumental_only,
                key=args.key,
            ),
            weights=weights,
            limit=args.limit,
            artist_limit=args.artist_limit,
        )
    except TimbreError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError as error:
        print(TimbreError(ErrorCode.CATALOG_ERROR, str(error)), file=sys.stderr)
        return 1

    print(format_json(result) if args.json else format_table(result))
    return 0
