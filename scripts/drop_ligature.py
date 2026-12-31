import sys

from fontTools.ttLib import TTFont


def subtables(lookup):
    return [getattr(st, "ExtSubTable", st) for st in lookup.SubTable]


def called(lookup):
    return {
        rec.LookupListIndex
        for st in subtables(lookup)
        for rec in getattr(st, "SubstLookupRecord", None) or []
    }


def drop(font, glyph):
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup
    drawing = {
        i
        for i, lookup in enumerate(lookups)
        if any(glyph in getattr(st, "mapping", {}).values() for st in subtables(lookup))
    }
    rules = {i for i, lookup in enumerate(lookups) if called(lookup) & drawing}
    if not rules:
        sys.exit(f"no contextual rule draws {glyph}")
    if any(called(lookups[i]) != drawing for i in rules):
        sys.exit(f"the rule for {glyph} also draws something else")
    for record in gsub.FeatureList.FeatureRecord:
        feature = record.Feature
        feature.LookupListIndex = [i for i in feature.LookupListIndex if i not in rules]
        feature.LookupCount = len(feature.LookupListIndex)
    return sorted(rules)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: drop_ligature.py IN.ttf GLYPH OUT.ttf")
    source, glyph, target = sys.argv[1:]
    font = TTFont(source)
    print(f"dropped GSUB lookups {drop(font, glyph)}")
    font.save(target)
