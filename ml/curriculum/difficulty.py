"""Editorial beginner difficulty, based on prerequisites and calculation demands.

Levels are teaching estimates rather than playing ratings. Order within a level
is the recommended study order. Each entry includes the reason for its placement.
"""

LABELS = {1: "Beginner", 2: "Foundation", 3: "Intermediate", 4: "Advanced", 5: "Expert"}

OPENING_LEVELS = (
 (1, """
bishops|A natural developing move and a small set of central choices.
italian|Clear development and castling plans, with a quieter main line.
reti|Flexible first-move choices require understanding transpositions.
london|A repeatable setup with straightforward development.
 """),
 (2, """
scotch|Early exchanges make the centre easier to understand.
scandinavian|The early queen move introduces tempi and safe retreats.
caro|A clear pawn chain with several manageable structures.
queens|The offered pawn introduces development and central tension.
vienna|Flexible development and the timing of f4 need judgement.
rousseau|The early f-pawn offer requires checking king safety and central replies.
ponziani|The prepared central break creates tactical responses and requires move-order care.
alapin|A compact anti-Sicilian centre has clear plans and a few direct counterattacks to learn.
 """),
 (3, """
slav|Several central structures depend on the timing of the bishop and captures.
french|Closed chains and pawn breaks require longer-term planning.
ruy|Move orders, bishop decisions and slow manoeuvres increase complexity.
two-knights|Pressure on f7 creates forcing variations that must be calculated.
czech|A flexible black setup can transpose, so the plan depends on White's first moves.
nimzo-indian|The pin, bishop-pair decision and changing pawn structures require positional judgement.
 """),
 (4, """
deutz|The central sacrifice can enter sharp Max Lange positions with forcing exchanges.
sicilian|Many distinct structures and tactical races demand accurate preparation.
kings|Opposite-side attacks and central breaks require precise timing.
 """),
)

ENDGAME_LEVELS = (
 (2, """
wrong-bishop|Recognise the promotion corner and bishop colour.
 """),
 (3, """
connected-passers|Calculate the order of adjacent pawn advances.
rook-passer|Balance rook activity with the speed of the pawn.
 """),
 (4, """
philidor|Maintain the defensive barrier and switch to checks at the right moment.
queen-pawn|Calculate promotion threats and avoid stalemate.
rook-versus-pawn|Find accurate checks against an advanced pawn.
lucena|Coordinate the rook and king to build a bridge.
opposite-bishops|Assess blockades and create a second weakness.
 """),
 (5, """
triangulation|Calculate spare tempi and king routes precisely.
 """),
 (1, """
queen-mate|A basic mating pattern with a simple stalemate check.
ladder-mate|Two rooks can alternate checks to restrict the king.
 """),
 (2, """
rook-mate|Requires coordination with the king and careful stalemate avoidance.
opposition|Introduces key squares and the importance of whose turn it is.
pawn-race|Counting tempi and king routes takes some calculation.
 """),
 (3, """
bishop-pair-mate|The bishops must control complementary diagonals while the king assists.
rook-activity|Active rooks and pawn placement create several competing plans.
minor-ending|Compare bishop and knight activity against pawn weaknesses.
 """),
 (4, """
bishop-knight-mate|The mating technique requires precise coordination and a correct corner.
two-knights-mate|Distinguish cooperative mating patterns from generally drawn two-knight endings.
 """),
)

CONCEPT_LEVELS = (
 (1, """
king-safety|Recognise exposed kings and basic attacking lines.
forcing-moves|Start calculation with checks, captures and threats.
meet-threats|Identify immediate threats and safe replies.
defend-f7|Recognise a common early attack on the king.
scholars-mate|Spot and prevent a simple two-piece mating threat.
fools-mate|Recognise the shortest mating pattern.
open-files|Find useful rook files and entry squares.
 """),
 (2, """
pawn-breaks|Connect a pawn advance to a change in the centre.
pawn-chains|Identify the base and direction of a pawn chain.
bishop-activity|Compare a bishop's scope with its own pawns.
outposts|Recognise supported squares for a knight.
exchange-decisions|Evaluate the position left after a trade.
exchange-workshop|Compare multiple recaptures, forcing alternatives and resulting endings.
piece-coordination|Notice how pieces support the same target.
defensive-trades|Remove an attacker while preserving king safety.
king-escape|Create an escape square before threats arrive.
passed-pawns|Identify and support a passed pawn.
kings-gambit|Understand the immediate f-pawn offer and central response.
kings-gambit-defence|Compare accepting White's pawn offer with a calm decline.
queens-gambit|Balance central influence against the c-pawn offer.
evans-gambit-defence|Choose how to meet the bishop-side pawn offer without losing tempi.
evans-gambit|Trade a flank pawn for development and central tempi.
queens-gambit-defence|Compare accepting the c-pawn with maintaining a solid centre.
back-rank|Recognise a trapped king and defensive escape squares.
knight-fork|Calculate a short double attack.
skewer|Recognise an attack that exposes a second target.
 """),
 (3, """
prophylaxis|Anticipate the opponent's plans before selecting your own.
minority-attack|Plan a pawn advance against a larger opposing pawn group.
opposite-castling|Compare attacking tempi on opposite wings.
initiative-tempo|Judge when a threat gains time for development.
favourable-endgames|Compare resulting endings before exchanging.
isolated-pawn|Balance piece activity against a lasting pawn weakness.
hanging-pawns|Decide when a paired pawn centre should advance.
calculate-exchanges|Track recaptures and the final position accurately.
visualize-position|Maintain an accurate mental board over several moves.
legals-mate|Calculate a tactical queen offer and the mating follow-up.
fried-liver|Evaluate a forcing attack against an exposed king.
scotch-gambit|Assess development after an early central pawn offer.
scotch-gambit-defence|Meet early bishop pressure with development and central counterplay.
vienna-gambit|Calculate the central response to a kingside pawn offer.
vienna-gambit-defence|Compare accepting the f-pawn with a timely central counter.
rousseau-gambit-defence|Compare central replies to the early f-pawn advance.
danish-gambit|Weigh rapid development against material investment.
danish-defence|Compare accepting the second pawn with challenging the centre.
smith-morra|Judge open files and tempi after the central offer.
smith-morra-defence|Meet the open-file initiative without losing development time.
budapest-gambit|Balance pawn recovery against active piece play.
budapest-gambit-defence|Choose when to hold or return the pawn under pressure.
blackmar-diemer-defence|Reduce the attack while keeping the king and centre sound.
shilling|Identify the tempting capture and its tactical answer.
fishing-pole|Recognise the danger of opening lines around the king.
elephant-trap|Calculate the checking intermezzo before capturing.
 """),
 (4, """
positional-sacrifices|Assess lasting compensation without a forced tactical payoff.
deutz-gambit-defence|Calculate forcing central captures in the open Italian position.
reply-tree|Compare several defensive replies and their consequences.
strong-moves-masterclass|Calculate competing candidates, quiet ideas and sacrifices against strong defences.
self-analysis-masterclass|Assess unfamiliar positions and test independent annotations against reference lines.
benko-gambit|Evaluate long-term queenside pressure for a pawn.
benko-gambit-defence|Balance pawn acceptance against persistent queenside pressure.
albin-gambit|Calculate a sharp central counterattack and promotion threats.
albin-gambit-defence|Restrict the advanced pawn and choose a safe way to develop.
blackmar-diemer|Judge sustained initiative against a developed defence.
 """),
)

def _build():
    result = {}
    for groups in (OPENING_LEVELS, ENDGAME_LEVELS, CONCEPT_LEVELS):
        for level, entries in groups:
            for line in entries.strip().splitlines():
                ident, reason = line.strip().split("|", 1)
                if ident in result:
                    raise ValueError("Duplicate difficulty: " + ident)
                result[ident] = {"level": level, "label": LABELS[level],
                                 "reason": reason, "order": len(result)}
    return result

RATINGS = _build()

def difficulty(ident):
    return RATINGS[ident]

def easiest_first(items):
    return sorted(items, key=lambda item: (difficulty(item["id"])["level"],
                                           difficulty(item["id"])["order"]))
