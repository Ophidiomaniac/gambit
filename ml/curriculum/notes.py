"""Original teaching notes. Research references are maintained in RESEARCH.md."""

# Recognition, planning, counterplay, transition.
OPENINGS = {
    "scotch": (
        "The early d4 exchange removes both central pawns from the d-file. The knight usually recaptures on d4, making development and pressure on that knight important.",
        "Develop with tempo and support the centre with pieces. Before trading on c6, compare the damaged pawns with the activity given to Black's bishops.",
        "Black can develop the bishop to c5 or challenge the knight. Check threats against d4 and the white king before grabbing another pawn.",
        "With an open centre, king safety and rook activity often decide the middlegame. After exchanges, inspect the remaining pawn islands and open files."),
    "vienna": (
        "Nc3 supports e4 without committing the king's knight. White can build a centre with d3 or challenge e5 with f4, each with different king-safety costs.",
        "Develop the kingside and decide whether f4 gains useful space. If the f-pawn is captured, calculate e5 and the opponent's central reply.",
        "Black can contest the centre with ...d5 or develop calmly. Do not assume the f-pawn advance is safe just because e4 is defended.",
        "When the centre locks, look for a kingside plan supported by development. If it opens, prioritise the king and active central files."),
    "slav": (
        "The c6-d5 chain supports the centre while the light-squared bishop can leave its starting square. White often challenges d5 with c4.",
        "Develop the bishop before closing it in with ...e6 when tactics permit. If taking on c4, plan how to return or hold the pawn safely.",
        "White can pressure d5 or use a4 to challenge a pawn on b5. Check whether the bishop on f5 can be attacked with Nh4 or a central push.",
        "After central exchanges, compare the activity of the bishops and the open c-file. A healthy structure can support a gradual central break."),
    "scandinavian": (
        "Black challenges e4 immediately with ...d5. After the usual exchange, the queen may visit d5 while White develops with an attack.",
        "Choose a safe queen square, develop the minor pieces and contest d4. The queen's route should not block your own development.",
        "White may gain time by attacking the queen. Consider the ...Nf6 alternative and check the cost of leaving the d5 pawn available.",
        "When development catches up, compare White's central space with Black's targets and pawn structure. Seek a timely central break."),
    "italian": (
        "Bc4 eyes f7 while the e4 pawn supports central space. With d3 the centre is often stable enough for a slower manoeuvring game.",
        "Castle, support e4 and prepare c3-d4 when it opens favourable lines. A bishop retreat can preserve the diagonal for a later attack.",
        "Black can mirror development or challenge d4. Against an early b-pawn offer, inspect whether holding the extra pawn costs development.",
        "Look for the central break and the best square for each knight. If the centre stays closed, improve your least active piece before attacking."),
    "ruy": (
        "Bb5 attacks the knight defending e5. The pressure is indirect, and the bishop may retreat rather than immediately exchange.",
        "Castle and prepare c3-d4 or reposition the knight. Compare keeping the bishop with exchanging on c6 and changing Black's pawns.",
        "Black can question the bishop with ...a6 or take on e4 in some lines. Calculate central tactics before assuming the e-pawn is safe.",
        "The middlegame often rewards patient manoeuvres. Track the c-file, the d4 break and the route of the queenside knight."),
    "sicilian": (
        "The c-pawn challenges White's d-pawn from the flank. After the usual exchange, the positions are asymmetric and Black often has a half-open c-file.",
        "Develop toward the centre and decide between ...d5 and queenside pressure. In open lines, compare king safety before launching pawn advances.",
        "White may avoid the open centre with an early Nc3 or f4. Against a rapid attack, check the centre and the timing of counterplay.",
        "With opposite-side castling, count tempi to open files near each king. With kings on the same side, activity and the c-file may matter more."),
    "french": (
        "The e6-d5 chain supports Black's centre. White's e5 gains space and restricts the g8 knight, while Black's light bishop can be enclosed.",
        "Challenge the base on d4 with ...c5 and consider pressure from ...Qb6. Find a useful route for the bishop if the centre remains closed.",
        "White may defend d4 or exchange in the centre. Check whether an attack on b2 allows White to develop with a tempo.",
        "If the chain breaks, reassess the open files and the formerly restricted bishop. In a closed centre, play often develops on the wings."),
    "caro": (
        "The c6 pawn supports ...d5 while the light-squared bishop remains free to develop. White can advance e5, exchange, or develop Nc3.",
        "Develop the bishop before ...e6 when possible, then complete development and castle. Watch for tempi gained against the bishop.",
        "White can gain space with e5 and chase the bishop with g4. Check whether retreating leaves a stable centre or a timely break is needed.",
        "After exchanges, Black may face an isolated central pawn. Compare its activity with the cost of defending it and use the open files."),
    "queens": (
        "The c-pawn challenges d5 and invites Black to decide the centre's structure. If accepted, White can recover it while developing.",
        "Develop the minor pieces and prepare e4 when supported. Against a firm pawn chain, improve pieces before opening the centre.",
        "Black can accept, decline with ...e6, or support d5 with ...c6. Compare how each choice affects the light bishop and central breaks.",
        "An isolated pawn or hanging pawns may emerge. Decide whether activity justifies the weakness and which exchanges favour your side."),
    "london": (
        "The bishop develops to f4 before e3 closes the pawn chain. The d4 and e3 pawns provide a stable base for development.",
        "Develop Nf3 and c3 as needed, then consider e4 or a kingside manoeuvre. Coordinate the pieces around a concrete target.",
        "Black can challenge d4 with ...c5 or pressure b2 with ...Qb6. Check the bishop and centre before following a routine setup.",
        "Once development is complete, identify a useful pawn break and the opponent's counterplay. The same setup can lead to very different middlegames."),
    "kings": (
        "Black fianchettoes the king's bishop and allows White a broad centre. The bishop's long diagonal becomes important when the centre opens.",
        "Castle and prepare ...e5 or ...c5. Choose the break after checking White's central support and the safety of both kings.",
        "White can advance the centre or seek queenside space. Against a locked centre, weigh a kingside attack against White's queenside counterplay.",
        "A closed centre can support opposite-wing attacks. If the centre opens, active pieces and king safety take priority over a memorised pawn storm."),
}

ENDGAMES = {
    "queen-mate": ("The queen can restrict the king from a distance. Covering its last legal square without check can cause stalemate.", "Form a smaller box with the queen, then approach with your king. Leave the defender a legal move unless delivering mate.", "Before moving the queen close, check whether the enemy king can capture it. Finish with the king protecting the mating square."),
    "rook-mate": ("A rook cuts off a rank or file, but needs help from the king to force mate.", "Bring the king closer while the rook confines the defender. Shrink the available space when the kings are in a favourable opposition.", "Check for stalemate and rook capture before each move. Deliver mate with the rook protected or safely distant."),
    "opposition": ("When kings face each other with one square between them, the side to move may have to yield ground. Pawn moves can change whose turn matters.", "Identify the pawn's key squares and whether the attacking king can enter them. Use spare pawn tempi only after calculating the resulting opposition.", "Test the position with the other side to move. A familiar shape can change from win to draw with the move order."),
    "pawn-race": ("A passed pawn can promote if the enemy king and pawns cannot stop it. The king's influence depends on whose turn it is.", "Count moves to promotion for both sides, including checks and captures. Use the square of the pawn as a quick king-distance test.", "Promotion with check can change a race. Calculate the first promotion and the opponent's reply before assuming the faster pawn wins."),
    "rook-activity": ("Rooks usually work best on open files with access to targets. A passive rook can be tied down to a single pawn.", "Activate the rook against enemy pawns and seek checks from the side or rear. Bring the king toward the centre when checks permit.", "Compare the activity after a rook exchange. A pawn ending may be drawn or lost depending on opposition and passed pawns."),
    "minor-ending": ("Bishops reach distant targets on one colour; knights can blockade on either colour but need time to cross the board.", "Centralise the king and identify stable squares for the minor piece. Compare pawn weaknesses on both wings and which pieces can attack them.", "A trade may create a favourable pawn ending or remove your best defender. Calculate the king route and remaining pawn tempi first."),
    "ladder-mate": ("Two rooks can alternate checks to confine the king to fewer ranks or files.", "Keep the rooks separated and make sure the checking rook cannot be captured. The second rook cuts off the next escape line.", "At the edge, confirm the king is in check and has no escape. Avoid lining both rooks up where one king move attacks them."),
    "bishop-pair-mate": ("The bishops cover opposite square colours. Their combined diagonals restrict the king, while your king closes nearby escape squares.", "Move the king toward the defender and use the bishops to build a diagonal barrier. Maintain protection as the barrier moves.", "Drive the king to the edge and coordinate the final check. Check for stalemate before tightening the net."),
    "bishop-knight-mate": ("A bishop and knight can force mate against a lone king, but the mating corner must match the bishop's colour.", "Use the king to approach and the knight to cover escape squares the bishop cannot reach. Steer the defender toward a matching corner.", "The defender may head toward the wrong corner. Rebuild the barrier and watch for stalemate while the knight changes route."),
    "two-knights-mate": ("Two knights can deliver mate in a trapped position, but cannot force it against a lone king with best defence.", "Recognise the squares controlled by each knight and the king. In a composed mating net, calculate the king's legal escapes before checking.", "Distinguish a mating pattern from a forced win. An additional enemy pawn can change the theory, so assess its moves separately."),
}

MIDDLEGAMES = {
    "exchange-workshop": ("An exchange changes the activity, structure and safety of the remaining pieces.",
        "Compare accepting, retreating and counterattacking before committing. Calculate the recaptures.",
        "Check intermediate moves and whether the opponent can decline the trade.",
        "Reassess the remaining pieces and pawn structure before choosing the next plan."),
    "minority-attack": ("A minority attack uses fewer pawns against a larger pawn group, often a and b against a, b and c.", "Prepare b4-b5 with pieces aimed at the resulting c-pawn weakness. If the opponent exchanges, inspect the open files.", "The defender may answer in the centre or advance the c-pawn. Check whether your advance creates a target or releases tension.", "After the structure changes, attack the weak pawn with enough pieces and avoid exchanging every active piece."),
    "opposite-castling": ("When kings castle on opposite wings, pawn advances can open lines against the enemy king while your king is on the other side.", "Count the moves needed to open a file and place a rook or queen behind the advancing pawns.", "The defender can counterattack on the other wing or break in the centre. Calculate checks and captures before continuing.", "Once a file opens, compare threats on both kings. An apparently fast attack can fail if the opponent gives check first."),
    "piece-coordination": ("Coordinated pieces defend one another, cover complementary squares and attack the same weaknesses.", "Identify your least active piece and give it a route toward a useful square. Count attackers and defenders around a target.", "The opponent may trade a key defender or create a second threat. Recount the pieces after each exchange.", "Open a file when your pieces can use it. A supported central break can activate a bishop and rook together."),
    "initiative-tempo": ("The initiative means making threats that limit the opponent's choices. A tempo is valuable when a move improves your position while demanding a reply.", "Develop with a threat or attack a loose piece, then use the gained time for a central break or safer king.", "A defender may ignore a harmless threat or answer with a stronger one. Calculate forcing counterplay before counting a tempo as won.", "When the threats run out, compare the lasting position. Repeated queen moves can give back the time you gained."),
    "positional-sacrifices": ("A positional sacrifice gives material for lasting advantages such as open lines, a blockade or a weak enemy king.", "Name the compensation before sacrificing. Identify the pieces that will use the new squares or files and calculate immediate captures.", "The opponent may return material to neutralise your activity or trade the attacking pieces. Test that defence before committing.", "Reassess after forcing moves end. If compensation depends on one attack, check whether it can be stopped."),
    "favourable-endgames": ("A favourable endgame is a simplified position where king activity, pawn structure or piece placement favours you.", "Picture the board after all recaptures. Compare passed pawns, weak pawns and the activity of both kings and rooks.", "The opponent may decline the exchange or seek counterplay before it. Calculate the route to the ending as well as the ending itself.", "Choose a concrete first move in the ending, such as activating a rook or approaching a key square. Avoid automatic exchanges."),
    "pawn-breaks": ("A pawn break challenges an opposing pawn and changes the structure.", "Prepare the break by placing pieces behind the opening file or diagonal.", "Calculate captures and advances. The opponent may open a file toward your king instead.", "Compare resulting pawn weaknesses and decide which piece should occupy the newly opened line."),
    "open-files": ("An open file has no pawns; a half-open file has no friendly pawn.", "Place a rook where it can enter the enemy position or attack a fixed target.", "The opponent can contest the file or block entry with a piece. Check exchanges on the entry square.", "Use the file to invade or shift the rook if the target is defended. A file alone is no advantage."),
    "outposts": ("An outpost is a stable square for a piece that enemy pawns cannot readily attack.", "Support the square with a pawn and consider a knight route that does not lose time.", "The opponent may exchange the outpost piece or challenge its support. Check the resulting structure.", "Pressure several targets from the outpost. Avoid occupying a square from which the piece has no useful influence."),
    "bishop-activity": ("A bishop needs useful diagonals and targets on its square colour.", "Compare the bishop's scope with the pawn structure and find a route to a more active diagonal.", "The opponent may block a diagonal or trade your active bishop. Examine which side benefits from the exchange.", "A pawn break can free the bishop, but calculate the weaknesses it creates first."),
    "prophylaxis": ("Prophylaxis means anticipating the opponent's best plan before choosing your own move.", "Ask what the opponent would play if given a free turn. Find a move that prevents it while improving your position.", "Check whether the threat is real through calculation. An unnecessary defensive move can give away the initiative.", "After the opponent responds, reassess the position and resume your active plan."),
    "exchange-decisions": ("An exchange changes both material and the roles of the remaining pieces.", "Compare piece activity before and after a trade. Identify which side benefits from the removal.", "The opponent may recapture differently or insert a forcing move. Calculate those options first.", "Use the new pawn structure or open file to make a concrete plan after the trade."),
    "king-safety": ("King safety depends on pawn shelter, open lines and the pieces available to attack.", "Count attackers and defenders near the king. Improve the least useful defender or close a dangerous line.", "Check forcing moves before pushing a shelter pawn. The opponent may exploit the square or file it leaves.", "When queens are exchanged, reassess whether the king can become an active endgame piece."),
}

# Recognition, practical plan and defensive test for the other concept courses.
CONCEPT_NOTES = {
    "self-analysis-masterclass": ("Assess material, king safety, activity and pawn structure before consulting an engine.",
        "Compare candidate moves against the opponent's strongest replies.",
        "Verify your assessment with a reference line and record where your reasoning changed.",
        "Turn recurring mistakes in your own games into specific study questions."),
    "strong-moves-masterclass": ("A strong candidate answers the opponent's threats while improving the position.",
        "List forcing and quiet candidates, then calculate the strongest reply to each.",
        "A sacrifice needs concrete compensation. Check acceptance, refusal and counterchecks before committing.",
        "Compare the final positions and repeat the same routine in a new position."),
    "kings-gambit": ("The f-pawn offer draws Black's e-pawn away from the centre and opens the f-file.", "Develop Nf3 and prepare d4 while checking the safety of the king on e1.", "Black can hold the pawn with ...g5 or return it to develop. Calculate the central reply before chasing the pawn."),
    "queens-gambit": ("The c-pawn challenges d5 and can be recovered when Black spends time holding it.", "Develop while preparing to take on c4, or support the centre if Black declines.", "Compare ...dxc4, ...e6 and ...c6. Each changes which central break is available."),
    "evans-gambit": ("The b-pawn drives the bishop away and buys time for c3 and d4.", "Use the open lines to develop and castle. The centre is the main compensation for the pawn.", "Black can decline or return material to challenge d4. Check the resulting central exchanges."),
    "benko-gambit": ("The queenside pawn offer opens files for Black's rooks and a long diagonal for the bishop.", "Place the rooks on the open files and pressure the queenside while keeping the centre stable.", "White can return a pawn or refuse the offer. Check whether Black still has active pieces without the open files."),
    "scotch-gambit": ("Bc4 develops while White leaves the d4 pawn available to capture.", "Castle and use the bishop's pressure on f7 to support a central break.", "Black can respond with ...d5. Calculate the bishop's retreat and the central exchanges before pursuing an attack."),
    "vienna-gambit": ("Nc3 supports e4 before f4 challenges Black's centre.", "After a capture on f4, examine e5 with tempo on the knight and develop quickly.", "Black can challenge with ...d5. Test the king's safety and central exchanges before taking more space."),
    "danish-gambit": ("White offers queenside pawns to open the bishops' diagonals.", "Develop both bishops and castle while the centre is open. Compare returning a pawn with maintaining the initiative.", "Black may return material to develop and close the attack. Count the resulting material only after the forcing sequence."),
    "smith-morra": ("The c- and d-pawns can be offered to open central files against the Sicilian.", "Develop with Bc4 and Nf3, castle, and use the open files before Black consolidates.", "Black can decline or give back material. Check whether a central ...d5 break frees the position."),
    "albin-gambit": ("Black advances the d-pawn into White's position after the Queen's Gambit.", "Support the advanced pawn and develop around it. Its space is useful only while it restricts White.", "White can challenge the pawn with piece pressure or an appropriate pawn move. Check tactical replies before supporting it."),
    "budapest-gambit": ("Black offers the e-pawn and attacks it with a developing knight.", "Use active development to pressure e5 and prepare a useful bishop placement.", "White can return the pawn to gain time. Compare the resulting development before choosing to recover material."),
    "blackmar-diemer": ("White offers a central pawn to open the f-file and develop attacking pieces.", "Develop with tempo and castle before bringing the queen into the attack.", "Black can decline the gambit or trade attackers. Check whether the f-file actually provides a useful target."),
    "danish-defence": ("Declining or returning gambit material can reduce the bishops' attacking scope.", "Develop quickly and challenge the centre. Returning a pawn may let the king castle safely.", "White can keep the initiative by opening another line. Calculate checks before taking the next offered pawn."),
    "scholars-mate": ("The queen and bishop can threaten f7 together early in the game.", "Identify the threat and defend f7 with a developing move. Then gain time against the exposed queen if safe.", "White can change the threat with another queen move. Recheck the diagonal and avoid creating a new weakness."),
    "legals-mate": ("The apparent pin on the knight can conceal a mating attack by the minor pieces.", "Calculate the checks after the queen is captured and identify the squares controlled by each piece.", "The defender can decline the queen or change the bishop's route. Check the king's escape squares in each line."),
    "fried-liver": ("A knight sacrifice on f7 can drag the king into the open when the bishop supports it.", "Calculate the queen's check and the next developing move before committing the knight.", "Black can choose a different central defence or king route. Do not assume the familiar sacrifice works in every position."),
    "elephant-trap": ("A tempting queen capture can allow an intermediate check in the Queen's Gambit.", "Calculate the check, the forced interposition and the final recapture before counting material.", "White can develop instead of taking the poisoned pawn. Look for a quiet move that avoids the tactic."),
    "fools-mate": ("Early pawn moves can expose the diagonal toward the king on e1.", "Before launching the queen, confirm the diagonal is open and the king has no defence.", "White can prevent the pattern by controlling the diagonal or developing safely. Inspect the weaknesses left by each pawn move."),
    "shilling": ("An early knight capture can leave the knight vulnerable to a sequence of queen checks.", "Follow the checking route and identify the squares that trap the knight.", "White can decline the tempting capture. Check whether Black's queen can be chased with development."),
    "fishing-pole": ("A knight on g4 can tempt a pawn advance that opens the h-file.", "Calculate the captures and the queen's route to h4 before accepting the sacrifice.", "The defender can refuse the bait or move a threatened piece. Check whether the queen has enough support."),
    "back-rank": ("A king boxed in by its own pawns may have no escape from a rook or queen check.", "Look for a capture or deflection that opens the back rank. Verify that the checking piece cannot be taken.", "The defender may create an escape square or cover the entry file. Check whether that move introduces another threat."),
    "knight-fork": ("A knight can attack two valuable pieces from one square, even when lines are blocked.", "Start with checking forks and verify that the knight survives the reply.", "The king may move to a square that protects the second target. Check captures and interpositions where relevant."),
    "skewer": ("A check can force the king away from a valuable piece behind it on the same line.", "Find the checking square, then inspect every legal king move and the subsequent capture.", "A defender may interpose a piece or capture the attacker. Check whether the line remains open."),
    "forcing-moves": ("Checks, captures and threats provide a useful starting list for calculation.", "Examine the opponent's strongest reply to each candidate and continue until the position becomes quiet.", "A forcing move can be inferior if the reply is stronger. Compare the final position with a quiet alternative."),
    "calculate-exchanges": ("An exchange sequence can change both material and the activity of the remaining pieces.", "List the attackers and defenders of the square, then calculate captures in their actual order.", "Look for an intermediate check or a different recapture. Recount material only after the sequence ends."),
    "visualize-position": ("Visualization means tracking which squares and pieces change during a line.", "After each move, name the vacated square, new threats and any piece removed from the board.", "A discovered attack can invalidate an apparently legal move. Check king safety in the final position."),
    "reply-tree": ("A candidate move is only as reliable as your examination of the opponent's replies.", "Compare the most forcing defence with a quiet improvement and carry both lines to a stable position.", "The opponent may counterattack instead of defending. Test the reply that is hardest for your plan."),
    "meet-threats": ("A threat matters when the opponent can carry it out successfully on the next turn.", "Name the threatened target and find a response that also improves a piece if possible.", "Calculate the opponent's forcing alternative. A direct defence can fail to a second threat."),
    "defend-f7": ("The f7 square initially has only the king as a defender.", "Compare developing a defender with a central counterattack. Choose the response that preserves king safety.", "Check the queen and bishop's lines after each move. The opponent may change the target."),
    "defensive-trades": ("Trading an attacker can reduce pressure on the king or an important square.", "Compare which pieces remain and whether the recapture opens a file or diagonal.", "The opponent can decline the exchange or insert a check. Calculate that option before offering the trade."),
    "king-escape": ("A safe escape square can remove a back-rank threat, but pawn moves can expose new lines.", "Identify the threatened check and consider castling, covering the file or creating an escape square.", "Check whether the escape square is attacked. Look for a stronger opposing threat after a pawn move."),
    "isolated-pawn": ("An isolated queen's pawn has no friendly pawn on an adjacent file.", "Use the space and active pieces to prepare a central break. Against it, consider a blockade on the square in front.", "The pawn can become weak after exchanges, but removing active defenders may give the opponent time to advance."),
    "pawn-chains": ("A pawn chain consists of pawns supporting one another diagonally.", "Identify the base and prepare a break against it. The side with space can also attack the chain's head or flank.", "Calculate the resulting open files. Breaking the chain may activate the opponent's bishops."),
    "hanging-pawns": ("Adjacent central pawns can gain space while lacking neighbouring pawn support.", "Keep pieces active behind the pair and compare the timing of an advance with maintaining tension.", "An advance may leave a backward pawn or an outpost. Check whether the opponent can blockade both pawns."),
    "passed-pawns": ("A passed pawn has no opposing pawn on its own or adjacent files able to stop it.", "Support the pawn with king or rook and calculate promotion races before advancing.", "The defender can blockade or sacrifice material to stop promotion. Count checks and captures in the race."),
}

OPENINGS.update({
 "bishops": (
  "Bc4 eyes f7 from move two. The uncommitted g1 knight makes the move order different from the Italian Game.",
  "Choose a quiet d3 setup or prepare d4. Develop the knight when it supports your central plan.",
  "Black can meet Bc4 with ...Nf6, ...Bc5 or ...c6. Against ...c6 and ...d5, check whether the bishop needs to move.",
  "After development, compare central tension and king safety. A quick queen sortie can lose time if Black develops with threats."),
 "two-knights": (
  "The knights develop to f3 and c6 before ...Nf6 attacks e4. Ng5 adds a second attacker to f7.",
  "Use ...d5 to counter in the centre. After exd5, ...Na5 attacks the bishop and changes the tactical balance.",
  "The Fried Liver and Traxler are sharp branches. The former exposes the king after Nxf7; the latter counterattacks f2 and requires precise calculation.",
  "When the forcing moves end, compare material with king safety. Complete development before trying to hold extra material."),
 "deutz": (
  "The Deutz arises in the Italian after both sides develop, White castles and plays d4. The centre can open immediately.",
  "After ...exd4 consider e5, which attacks the f6 knight. Calculate ...d5 and the resulting exchanges before committing.",
  "The Scotch reaches d4 earlier. Black can also capture on d4 with a bishop or knight, changing the tactical balance.",
  "In open positions, development and exposed kings can outweigh a pawn. Recount material and forcing checks after each exchange."),
 "rousseau": (
  "Black answers Bc4 with ...f5, attacking e4. Advancing the f-pawn also opens lines toward the black king.",
  "Against d3 or d4, calculate the central captures and develop the kingside. A pawn offer is only useful if the activity is real.",
  "The classical Italian develops ...Bc5. White can decline the gambit, accept it or counter in the centre.",
  "If the centre opens, prioritise king safety and development. If it closes, assess whether the f-file gives either side useful activity."),
})

ENDGAMES.update({
 "lucena": ("The pawn is one step from promotion and the king often blocks its own pawn. Side checks can stop the king escaping.",
  "Cut off the enemy king, then place the rook so it can interpose against a check. Calculate the king's escape and promotion.",
  "A premature pawn push or rook move can lose the pawn. Check whether the defending rook can keep checking from the side."),
 "philidor": ("The defending rook can hold the sixth rank against the attacking king while the pawn remains behind it.",
  "Maintain the barrier until the pawn advances. Then seek checks from behind, keeping the rook safe.",
  "If the rook leaves the barrier too early, the king may advance. Check whether side checks remain available."),
 "rook-passer": ("A passed pawn can tie a rook to defence. A rook behind the pawn often supports or attacks it from a safe distance.",
  "Compare activity from the rear with checks against the king. Count how many moves the pawn needs to promote.",
  "A rook behind a pawn is a useful rule of thumb. Verify that the rook cannot be trapped or exchanged into a lost pawn ending."),
 "opposite-bishops": ("Each bishop controls a different set of squares, so a blockade can be difficult to break even with extra pawns.",
  "Use the king to attack squares your bishop cannot reach. Seek a second weakness or a passed pawn on the other wing.",
  "A pawn advance can fix targets on the bishop's colour. Check the opponent's blockade before exchanging pawns."),
 "wrong-bishop": ("A rook pawn can be drawn when its bishop cannot control the promotion corner and the defending king reaches it.",
  "For the defender, head for the corner. For the attacker, check the bishop's square colour and whether the king can be driven away.",
  "If the king is cut off or the bishop controls the promotion square, the result can change. Count the king's route."),
 "queen-pawn": ("A pawn near promotion threatens to become a queen. The defending king may create stalemate resources near the corner.",
  "Use checks to bring your king closer or force the pawn to advance. Keep the queen safe and calculate the promotion square.",
  "Capturing a pawn can stalemate the opponent. Before taking it, inspect every legal king and pawn move."),
 "triangulation": ("In king endings, the side to move can determine who must give up a key square.",
  "Compare a three-square king route with the opponent's available moves. Preserve the pawn structure while counting tempi.",
  "A spare pawn move or a different king route can defeat the plan. Verify the position after returning to the starting square."),
 "connected-passers": ("Adjacent passed pawns can protect each other as they advance, but their spacing and the enemy king matter.",
  "Bring the king forward and calculate which pawn advances first. Compare checks, captures and promotion with tempo.",
  "Pushing the leading pawn too far can leave it unsupported. Check whether the defender can blockade one pawn and take the other."),
 "rook-versus-pawn": ("A pawn close to promotion can force the rook to act immediately. King distance and checking routes determine the defence.",
  "Cut off the enemy king or check from the side. Calculate the promotion threat before moving the rook away.",
  "A careless check may let the pawn promote or the king attack the rook. Verify the next promotion square."),
})

OPENINGS["reti"] = (
    "The knight on f3 controls e5 and d4. Both central pawns remain flexible, so the eventual structure depends on Black's reply.",
    "Against ...d5, challenge the centre with c4 and consider g3 and Bg2. Castle before opening lines if the king is exposed.",
    "Black can mirror the fianchetto, play ...c5, or take on c4. Check whether the pawn can be recovered with tempo and whether the centre can advance.",
    "A later d4 or e4 break can turn the position into a familiar central structure. Compare the resulting pawn chains before choosing the break.")
