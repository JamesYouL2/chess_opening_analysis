# Motifs

A motif is a feature that is either there or not, such as an outpost or a passed pawn. Tactical motifs (forks, pins) win something at once.
Strategic ones are the steps of a plan.

**Press, O. and Golubev, A. (2026). Explaining Chess and Go with Discovered Motifs.** [arXiv 2610.23166](https://arxiv.org/abs/2610.23166).
*Read in part.*

- Language models propose motifs as small programs, which are tested on positions from Stockfish's continuations. A motif counts if it tells good
  continuations from worse ones in positions that it was not made from.
- Asked directly, models name features that do not carry over to new positions. Testing the motifs nearly triples the score.
- In the study with 15 chess masters, 13 more often chose the explanation that scored higher.
- Its concepts include king safety, piece safety, rook files, rooks on advanced ranks, outposts, passed pawns, connected and doubled pawns, the
  bishop pair, space, and favorable exchanges.
- *Limits for us:* the motifs explain which move Stockfish prefers. They do not say what people play, or what works for people.
- *For this project:* supports defining a motif as a yes-or-no property in code, and testing it on games that did not shape it.

**Banaee, H. and Lowry, S. (2026). Abstract Concept Modelling in Conceptual Spaces: A Study on Chess Strategies.**
[arXiv 2601.21771](https://arxiv.org/abs/2601.21771). *Read in part.*

- Describes strategies, such as an attack or a sacrifice, as regions in a space of a few measures, and a game as a path through it. A strategy is
  recognized when the path moves towards its region.
- Checked against expert comments on individual master games. The authors set the regions by hand.
- > systematic evaluation across large game corpora is required to establish reliability and generalisability claims
- *For this project:* the closest attempt to recognize plans in human games, and that missing evaluation is what we can add.

**Corbit, D. and Natarajan, S. (from about 2008). Strategic Test Suite.**
[Introduction by jomega](https://lichess.org/@/jomega/blog/strategic-test-suite-sts-introduction/heD2m8jC),
[the knight outposts set](https://talkchess.com/viewtopic.php?p=271409). *Search summaries only, as the pages did not open.*

- 1,500 positions to test engines, 100 for each of 15 strategic themes. They include undermining, open files and diagonals, knight outposts,
  advancing the f, g and h pawns, and simplification.
- Each position has a best move by engine analysis. It does not say how often a theme comes up or what it is worth in human games.
- *For this project:* a list of strategic themes that we did not make up.

**Poupart, Y. (2024). Contrastive Sparse Autoencoders for Interpreting Planning of Chess-Playing Agents.**
[arXiv 2406.04028](https://arxiv.org/abs/2406.04028). *Abstract only.*

- Compares pairs of continuations inside a chess network to find concepts that belong to its plans.
- *Limits for us:* about the plans of a network, and mostly judged by looking at examples.

**Schut, L. and others (2023). Bridging the Human-AI Knowledge Gap: Concept Discovery and Transfer in AlphaZero.**
[arXiv 2310.16410](https://arxiv.org/abs/2310.16410). *Abstract only.*

- Extracts new concepts from AlphaZero. Four top grandmasters got better at the positions that show them after studying them.
- *For this project:* concepts can be taught with examples, at least to the very best. Four players are too few to say more.

## Leads, not read

- McGrath, T. and others (2022). [Acquisition of chess knowledge in AlphaZero](https://pmc.ncbi.nlm.nih.gov/articles/PMC9704706/).
- Jenner, E. and others (2024). [Evidence of Learned Look-Ahead in a Chess-Playing Neural Network](https://arxiv.org/abs/2406.00877).
