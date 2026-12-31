Define `type Light { Red, Yellow, Green }` and `next(l: Light) -> Light` where Red goes to Green,
Green goes to Yellow and Yellow goes to Red. Also write `seconds(l: Light) -> Int`
returning 30 for Red, 25 for Green and 5 for Yellow. Starting from Red, print four lines,
each with the light printed directly with string interpolation followed by a space and its seconds,
moving to the next light after each line.
