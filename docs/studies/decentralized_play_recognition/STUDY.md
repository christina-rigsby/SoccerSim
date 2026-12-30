# **Decentralized Play Recognition Study**

## **Purpose**

This study tests whether a team can coordinate plays without a central
calling and instead with

-   \(1\) explicit communication alone and then

-   \(2\) with explicit communication and [sensing (the ability for
    > teammates to observe each other and catch on to what play other
    > players have initiated)]{.underline}.

Throughout this document, we call level (1) of decentralized play
calling "play calling without sensing" and level (2) "play calling with
sensing".

Through experimentation, we look to answer four questions:

> 1\. How many nearest neighbors, k, and how frequent communication, f,
> are needed for teammates to converge on a single play in time for it
> to be successful, with and without sensing?
>
> With sensing,
>
> 2\. When they settle on a different play than the one actually
> executed in our recorded game given a particular game state, is the
> result worse, equal or better than that observed in the recorded game?
>
> 3\. What costs and rewards are introduced when compared to
> decentralized play calling with communication alone (the degraded-view
> caller) and the original centralized play-calling system?
>
> 4\. Which design choices minimize those costs and maximize those
> rewards most?

The success measure throughout is the value of what the team ends up
doing, not how often the executed play is the same as that executed in
the recorded game where centralized play calling was used.

## **Central Play-calling System: Where things currently stand**

Each team runs at most one play at a time. A decision cycle runs when
the active play ends, possession changes, play restarts, or every 2
seconds while a play is running:

1\. Observe. The team builds its view of the game from the true state:
every player's position, velocity, capabilities and stamina, plus the
geometry layer.

2\. Filter candidates. A library play stays in only if it fits the
current phase (offense or defense), is not in its cooldown, can be
staffed by the role assignment, and passes its triggers and hard gates.

3\. Score. Each remaining play gets the score defined under Play scoring
below.

4\. Generate (optional, currently off). If no library play other than
the fallback scores above 0.03, the generator writes four new plays,
which are filtered and scored like the rest.

5\. Choose. The highest-scoring play is chosen. On a 2-second check, a
running play is replaced only if the best play beats it by more than
0.02 (the preemption margin); otherwise it continues.

6\. Execute. Players assigned to roles carry out their roles' steps. The
ball carrier, if not in the play, and unassigned players act on
skill-aware instincts: passing, carrying or holding by value, finding
space while we have the ball, or holding shape. The play ends on
success, abort or timeout, and its cooldown starts.

### **Play scoring**

The score that the central system computes for each play, which they
then use to choose a play.

> · Score = path value + w_critic × critic value − soft penalties − (λ ·
> assignment cost)

-   w_path: path value has no weight of its own in the code (effectively
    > w_path = 1).

-   Path value: the value of the play's path through the objective →
    > strategy → play graph, not the ball's path on the pitch: path
    > value = objective weight × game-state modifier + strategy weight.
    > The weights are hand-set in configs/ranking.yaml (for example,
    > retain possession 0.010, create chance 0.045 and score 0.060;
    > counter 0.012 and generated plays 0). The modifier raises
    > chance-creating objectives when trailing late in the game, and
    > possession objectives when leading late. Every play with the same
    > objective and strategy gets the same path value wherever the ball
    > is.

    -   EPV (expected possession value) does not enter the path value or
        > any other part of the score. Given the location of the ball
        > and every player, EPV is the probability that this possession
        > ends in a goal for us minus the probability it ends in one for
        > the opposing team. The geometry layer estimates it.

    -   Geometry layer: used to build and execute plays, by the
        > dashboard and by the graph encoder, but not in the score. It
        > contains 2 maps and an EPV proxy, updated based on the current
        > state:

        -   Pitch control: for each point, the probability that our team
            > would reach a ball played there first. It\'s built from
            > player positions, velocity, and capabilities.

        -   **xT (expected threat):** for each point, how valuable it is
            > to have the ball there, ignoring who is nearby and their
            > capabilities. We can consider those aspects by factoring
            > in the weakness and danger metrics, but for now, it is a
            > stagnant map that increases in value closer to our target
            > goal's position and falls toward the touchlines.

        -   **EPV proxy:** a single value at the ball rather than a map:
            > pitch control at the ball × xT at the ball, plus a
            > constant for having possession (mirrored and negated when
            > the opponent has the ball). It feeds the self-play rewards
            > that the critic learns from.

-   Critic value: the expected return of the play in EPV units, learned
    > by the critic (see Critic below).

-   The critic is switched off in the ranking config (equivalent to
    > w_critic = 0), so it is not currently used. When it is on, its
    > weight defaults to 1, and a replace_prior setting can make the
    > critic value alone decide the score, dropping path value,
    > penalties and assignment cost.

```{=html}
<!-- -->
```
-   Soft penalties:

  -----------------------------------------------------------------------
  **Penalty**            **Where it comes from**
  ---------------------- ------------------------------------------------
  Risk                   the play's soft_hints.risk

  Chain depth            the play's soft_hints.chain_depth

  Fatigue                the stamina of the players assigned to the roles

  Tactical fit           how well the assigned players match each role's
                         position hints

  Execution confidence   how well the assigned players' skills suit their
                         roles
  -----------------------------------------------------------------------

-   Each penalty is multiplied by a fixed weight from
    > configs/ranking.yaml before they are added: 0.02 × risk, 0.005 ×
    > chain depth, 0.015 × fatigue, 0.01 × tactical fit and 0.012 ×
    > execution-confidence gap.

```{=html}
<!-- -->
```
-   λ = 0.01, the parameter that decides how much assignment cost counts
    > against the play; changing λ never changes who fills which role.
    > It only changes how much a poorly fitting assignment lowers the
    > play's score relative to other plays.

-   Assignment cost: first, the cost of putting player p in role r is

> cost(p,r) = w_hint × position fit + w_pref × skill gap + w_dist ×
> travel time + w_fatigue × fatigue, with w_hint = 1, w_pref = 1, w_dist
> = 0.25 per second of travel and w_fatigue = 0.5.
>
> The Hungarian algorithm picks the pairing of players to roles that
> minimizes the total of these costs. The assignment cost used in the
> score is the average cost over the chosen pairs divided by a constant,
> 3.5 (= w_hint + w_pref + w_fatigue + 4 × w_dist, which treats about 4
> s of travel as the most expected), so it lies roughly between 0 and 1.

### **Critic**

Predicts 2 numbers:

> 1\. Expected return of the play, in EPV units. We call this the
> "critic value" because it is the value used to calculate the play
> value
>
> 2\. Chance the play succeeds

The critic value the critic learns to predict is the reward the
self-play logs record for each play, which counts:

> · the change in the EPV proxy from the play\'s start to its end;
>
> · +1 for a goal scored, −1 for a goal conceded;
>
> · 0.5 × (xG of our shots − xG of theirs);
>
> · a small penalty for losing the ball in our own half (a regain bonus
> when defending).
>
> The training target also adds the discounted rewards of the team\'s
> later plays in the same possession. That way, a play that sets up a
> shot shares the credit for it.
>
> The critic's state to 2 values mapping:

-   The state goes through the graph encoder: one node per player and
    > the ball, carrying positions, velocities and the other node
    > features, with edges carrying distance and relative velocity. The
    > encoder outputs a summary of the whole pitch, plus a separate
    > summary of the ball holder.

-   The play goes through a small transformer over the play\'s tokens,
    > the same tokens the generator writes, plus a learned tag for which
    > play it is.

-   Combining: the three summaries are joined and passed through a small
    > feed-forward network, which outputs the two numbers.

> It\'s trained on the library self-play logs, by minimizing squared
> error between the predicted and actual returns, so it predicts the
> average outcome.

## **Precondition: make communication and recognition necessary**

Currently, there is a central system that calls plays based on a perfect
view of the pitch and player capabilities. Once it calls a play, players
are immediately assigned to roles and begin executing their respective
tasks without the use of any communication. We must first add the need
for communication. Without sensing, one designated player calls plays,
in two variants: (a) a perfect-view caller, who is given the central
system's call, so only communication delay separates the team from the
central call; and (b) a degraded-view caller, who runs the central
ranking on its own view, degraded to the same level as in the sensing
scenario. In both, the call reaches the caller's k nearest teammates,
who relay it to their own k nearest teammates every f seconds. With
sensing, there is no designated caller: players whose urgency is above
thresh_u call out their ranked plays (see the consensus rules). Without
sensing, only players who have received a call, directly or relayed, are
available to be assigned to one of the play's roles. With sensing, these
players are the only ones guaranteed to be available; others are
available if they have "picked up on" the current play.

Next, we want to add a means by which players can initiate plays and can
catch onto which play is being executed rather than relying on explicit
communication alone. Removing the central play-calling system alone is
insufficient to render recognition necessary. The current implementation
has short cuts the players can take to reach consensus, without learning
this ability of observing and \"catching on\". Specifically, every
player sees the same perfect state, and the play ranking is close to
deterministic once training is complete, so every player could run the
play ranking algorithm alone and reach the same call without watching
anyone. Recognition becomes a real value-add only when players have
varying levels of knowledge and accuracy of their surroundings, encoded
in player-specific graphs summarizing play state (sensitivity analysis
on these graphs is left for experiments outlined in Information
Sensitivity Study: Graph Encoder Inputs). The play initiator (the player
who executes the first task of the play) chooses a play based on its own
local, degraded knowledge/view, which almost certainly differs from that
of all the rest of the players.

We perform analysis on communication requirements and play performance
with these 2 levels of decentralized play calling: (1) with
communication capabilities and (2) with communication and sensing
capabilities. The former works very similar to centralized play calling,
only introducing delay or failure in players being available to be
assigned to roles, plus, in variant (b), the cost of the caller's
degraded view. Meanwhile, the latter requires more consideration that we
now outline.

## **Decentralized execution with sensing**

As previously mentioned, each player has their own degraded graphical
summary of the pitch state. A player's graph only includes players
within their sight range, with perfect knowledge of their teammates'
capabilities and a degraded understanding of the capabilities of each
player on the opposing team, learned based on observations of their
behavior while they are within the observer's sight range.

Each tick, all players update at the same time; every player:

> 1\. **Updates** their own state picture, beliefs about opponents'
> capabilities, metrics used for consensus (danger, weakness, and
> urgency) based on each player's updated state picture, and beliefs
> about which play each teammate is executing.
>
> 2\. **Re-scores the plays** based on how beneficial the play would be
> given the player's current environment state knowledge, if the player
> thinks enough teammates have committed to the play (or will do so in
> time) to successfully execute it, and the cost of repositioning if
> needed to set up for the play.
>
> 3\. **Acts** in accordance with the role for which they are best
> suited in the play that looks "best" to them after applying consensus
> rules (outlined a little later), switching plays only when the gain of
> switching clears a pre-defined margin.

Beliefs about which play a teammate is executing come from the whole
team\'s movement and ball events, not only that teammate\'s. Each
candidate play, with its likely role assignment, predicts who should
move first, where, and what everyone else should be doing; each piece of
evidence counts by how well it separates the candidate plays. A first
step that only a few plays begin with sharply raises those plays.

-   **Play value/score.** The score that each player computes for each
    > play, which they then use to choose a play. As before,

> Score = path value + w_critic × critic value − soft penalties − (λ ·
> assignment cost),
>
> starting from the hand-set score as it stands (w_critic = 0). If the
> hand-set score proves a poor guide to outcomes, we test adding the
> critic (w_critic \> 0) and then using the critic alone. The critic
> ignores who fills each role, so it cannot see partial or late
> staffing, and it would be run on degraded graphs it was not trained
> on.

Every player re-scores plays; the team will hopefully converge on one
play as more players commit to it. How does play switching happen?
Suppose a teammate initiates play A, but due to a discrepancy in state
knowledge other players commit to play B and begin executing its steps.
Each player who acts in accordance to B demonstrates to their teammates
that they have committed to play B, making B easier to staff and A
harder, which pulls the rest toward B. The initiator re-evaluates too.
If teammates visibly commit to B, switching to B can beat persisting
with A. The consensus rules below more explicitly outline exactly how
players choose and switch between plays, but rely on 3 new metrics that
we define first.

### **Danger, weakness and urgency**

The consensus rules rank players by how urgent their situation is, which
needs two scores the system does not compute yet. Both will be computed
for every opponent over a fixed horizon, call it t_h seconds, from each
player\'s own view.

> • **Danger of opponent j** (we are on defense): the chance j receives
> the ball within t_h s × the threat where j will be in t_h s, judged
> from position and velocity × the chance j\'s skills turn that into a
> goal.
>
> Note that only one player can have the ball, so the opponents' chances
> of receiving it for any time span should add up to 1 minus the chances
> that either the current ball holder retains possession or we steal
> possession.\
> This computation will need to consider our nearby defenders\' skills,
> weighted by each defender\'s chance of being the one to engage j.
>
> • **Weakness of opponent j** (we are on offense): the chance j has to
> defend within t_h s × the threat of the space j protects in t_h s ×
> the chance j\'s skills fail to stop our attack.\
> This computation will need to consider our nearby attackers\' skills,
> weighted by each attacker's chance of receiving the ball near j.
>
> • **Urgency of team member i:** How much is at stake around player i
> and how likely is player i to have to deal with it? This is computed
> from the danger (on defense) or weakness (on offense) of each opponent
> near i, weighted by i\'s chance of being the one to engage that
> opponent.\
> Examples (thank you, AI lol):
>
> o On defense: our center-back is the nearest defender to a striker who
> is running into the box as a cross is about to come in. The striker is
> likely to receive the ball in a dangerous spot, so the striker\'s
> danger is high. Our center-back is the one most likely to engage that
> striker, so the center-back\'s urgency is high.
>
> o On offense: our fast winger is one-on-one with a slow fullback who
> has open space behind him. That fullback is likely to be beaten, so
> his weakness is high. Our winger is the one most likely to receive the
> ball near him, so the winger\'s urgency is high. On offense, urgency
> means opportunity rather than threat.
>
> • **Inputs**: positions and velocities in view, teammates\' known
> capabilities and each player\'s believed opponent capabilities, so the
> scores degrade with information as studied in the Information
> Sensitivity Study.

### **Consensus rules**

Every player applies the same ordered rules, so players with the same
information reach the same answer (therefore, differences originate from
differing world pictures). Those ordered rules are:

> 1\. **Apply hard gates.** Each play has hard gates written into their
> definition (what play phase the play is designed for (offense or
> defense), the play's cooldown period (the minimum elapsed time
> required between two executions of the same play), play triggers (e.g.
> player starting positions), etc.). Compute the probability of each of
> the hard gates being met, producing a set of probabilities P_g. Each
> player drops a play from further consideration if one of the elements
> of P_g is zero, meaning at least one of the play's hard gates won't be
> met.
>
> 2\. **Value guard.** Score each play by its value at the delay the
> team would actually achieve, not its value if executed perfectly. Each
> needed role\'s expected start time, from communication travel or
> catch-on time, gives the play's expected delay. The play's benefit is
> then discounted by the fraction of its value that survives that delay,
> while its penalties stay in full: value at delay = r × (path value +
> w_critic × critic value) − soft penalties − λ · assignment cost, where
> r is the smaller of two ratios, each clamped to between 0 and 1:
> expected xG at that delay ÷ expected xG with no delay, and probability
> of keeping possession at that delay ÷ that probability with no delay.
> A ratio whose no-delay value is too close to zero to be reliable is
> set to 1. Both are read from [the play's value-against-delay
> surface]{.underline} from the delay-tolerance test (further discussed
> in the "Communication requirements" and "Tests" sections later). Drop
> any play more than Δ below the best. A play that needs repositioning
> stays in if it is still clearly better when started late, so the team
> rearranges for it; being well set up for a play is no advantage in
> itself. Repositioning plays, which set up another play, compete here
> like any other play.
>
> 3\. **Gate sanity check.** Of the plays left, drop only those whose
> hard gates are almost certainly not met, drop plays for which (product
> P_g) \<= thresh_g
>
> 4\. **Deadline sanity check.** Of the plays left, drop only those
> almost certain to miss a deadline, with an estimated chance of meeting
> every deadline below thresh_d. Rule 2 already prices lateness, so this
> rule removes hopeless plays rather than deciding between good ones. If
> no play clears it, keep the one most likely to. For a committed
> player, the chance comes from its travel time to the role against the
> deadline; for an uncommitted one, from its chance of catching on
> before the deadline. A play\'s chance is the product over its needed
> roles.
>
> 5\. **Highest urgency leads.** Of the plays left, choose the one that
> *does most for the player with the highest urgency*.
>
> a\. We achieve "does most for the player with the highest urgency" by
> following the highest-urgency call: each player follows the call with
> the highest urgency it has received and executes the highest-ranked
> play on that caller's list that it can feasibly do (not ruled out for
> it by rule 1, and reachable in time under rule 4). Value is the
> caller's judgment, so receivers do not re-apply rule 2 to called
> plays.
>
> b\. With perfect information, all players would identify the same
> player as being the one with the highest urgency. With degraded
> information, dissonance on who is the most urgent player can occur.
> Players with an urgency above thresh_u call out their ranked list of
> plays and their own urgency.
>
> c\. If none of the plays on that list is feasible for the player, it
> moves to the next-highest-urgency call it has received; if there is
> none, it executes its own top remaining play.
>
> 6\. **First step taken breaks ties.** If the highest urgencies are
> within τ of each other, choose the tied play whose first step the
> player believes has already happened, since a step already taken is
> the strongest sign of which play the team is in. If none or several
> have, go to rule 7.
>
> 7\. **Stay put.** If still tied, keep the play most players are
> already committed to; the switching margin applies as before.

Putting a value check (priced at the expected delay) before a deadline
check in these consensus rules avoids two failures. With deadlines
first, the team could keep running mediocre plays because it is already
set up for them. With value judged as if executed perfectly, it could
chase a better play whose opportunity closes before it is staffed.

  ------------------------------------------------------------------------
  Parameter   Meaning                            Proposed start
  ----------- ---------------------------------- -------------------------
  thresh_d    Lowest acceptable probability of   0.2, low because this is
              meeting every deadline             only a sanity check

  Δ           How much lower a play\'s value at  0.02 EPV, the scale of
              its expected delay may be before   the ranking\'s preemption
              it is "much worse"                 margin

  τ           How close two urgencies must be to 10% of the highest
              count as equal                     urgency

  thresh_g    Lowest acceptable product of the   0.2, low because this is
              probabilities that each hard gate  only a sanity check;
              is met                             tuned with the work-plan
                                                 step 2 tables

  s_tol       How close a switched play's score  10% of the original
              must be to the original play's     play's score, as for
              score (both computed by the        "similarly good" plays in
              central system from its perfect    work-plan step 2
              view) for the switch to count as   
              reasonable in the k-f frontier     
              with sensing                       

  t_h         The horizon used to compute        3 seconds
              danger, weakness, and urgency,     
              used for consensus with sensing.   
              Shorter horizons lead to more      
              certainty in these metrics and     
              therefore, more similar            
              computations of these metrics      
              across players; longer horizons    
              might build in more foresight but  
              might differ across players,       
              potentially leading to a lack of   
              consensus.                         

  thresh_u    Above this urgency level, a player Top 30% of urgency metric
              will call out their ranked plays   values in recorded games
              and their urgency level for other  
              players to apply the "urgency      
              leads" consensus rule.             
  ------------------------------------------------------------------------

These parameters are tuned in the tests like the other design choices.

**The recognizer**

A small, learned model gives each player its belief about which play
each teammate is executing, trained from data the self-play logs already
hold.

> • **Inputs.** The last few seconds of movement and ball events: the
> graph encoding of each tick, followed by a short sequence model over
> time.
>
> • **Labels.** The logs record the true play and every player\'s role
> for each decision, so labels come free.
>
> • **Prerequisite.** Movement must be recorded at 10 Hz for many more
> episodes than today, where only a small sample of episodes keeps full
> tracking.
>
> • **Value-aware targets.** Training to name the logged play exactly
> would penalize good "mistakes", adaptive play calls that are different
> from the original, central play-calling system's call but end up being
> better. Use a soft target spread across plays worth about the same in
> that state, or train each player to choose the action that does best
> given its belief.
>
> • **Groups of interchangeable plays.** Plays that begin alike and are
> worth about the same in the same states can be grouped; mistakes
> within a group should cost little, which the regret test confirms.

## **Research Questions**

Again, the research questions outlined earlier were:

> 1\. How many nearest neighbors, k, and how frequent communication, f,
> are needed for teammates to converge on a single play in time for it
> to be successful, with and without sensing?
>
> With sensing,
>
> 2\. When they settle on a different play than the one actually
> executed in our recorded game given a particular game state, is the
> result worse, equal or better than that observed in the recorded game?
>
> 3\. What costs and rewards are introduced when compared to
> decentralized play calling with communication alone (the degraded-view
> caller) and the original centralized play-calling system?
>
> 4\. Which design choices minimize those costs and maximize those
> rewards most?

### **Communication requirements**

Now we can experiment toward answering our first 3 research questions.
We formalize these into further refined questions:

> 1\. What amount of delay is tolerated for each task of each play for
> the play to still be successful?
>
> 2\. Without sensing,
>
> o a.) what is the minimum number of nearest neighbors, k\*, with whom
> each teammate needs to be able to communicate, and maximum lapsed time
> between communications, f\*, needed for each play's roles to be filled
> in time for that role's tasks to be executed within the tolerated
> delay from (1)?
>
> o b.) what rewards come from k\* and f\* being met and what risks
> emerge from not meeting them?
>
> Note: The parameters k and f are tied to each other, for a message to
> cover the same distance in the same amount of time, if we shrink k, we
> also need to shrink f so that messages can be relayed quickly.
>
> 3\. With sensing,
>
> o a.) what k\* and f\* are needed for each play's roles to be filled
> in time?
>
> o b.) what rewards come from k\* and f\* being met and what risks
> emerge from not meeting them?

We seek to address subquestions 1, 2b, 3a, and 3b, and refer to
Lindsay's work for 2a.

**Subquestion 1: delay tolerance**

In the central system, where the play call and role assignment are
instant, take logged moments where a play was called and replay each
several times, delaying the start of one role's tasks by 0, 0.3, 0.6,
0.9, 1.2, and 1.5 seconds with everything else unchanged. Record, for
every role of every play at each delay length, the play's value measured
the same way as regret: the xG difference from the start of the play to
the end of that possession, and whether possession is kept at the end of
the possession (or at a fixed cut-off if it runs long). This gives two
value-against-delay surfaces per task, one for xG and one for the
probability of keeping possession. Because many replays contain no shot,
the xG surface needs more replays per starting state than the possession
surface to be reliable.

This will vary based on player positions and the capabilities of the
players filling particular roles (for example, a play can remain
successful with a bigger delay for faster players, or ones with less
distance to cover based on their starting position), so one observation
per play is not good enough.

For each play, if the play has n tasks across the various roles, then we
produce n pairs of plots, one pair for each task. For each play state at
which point the play is initiated, we increase the delay in each task's
execution time, keeping all else constant. We record the xG difference
and whether possession is kept, and plot a [pair of value-against-delay
curves (one for xG, one for possession kept)]{.underline} for each
starting state. After doing this for enough different starting states,
we have a collection of curves from which we create the two
[value-against-delay surfaces]{.underline}, whose z values approximate
the probability of the play achieving a certain xG, or of keeping
possession, given a certain amount of delay in that task's execution.

From this surface, we define a deadline for each task: the largest delay
at which both the expected xG and the probability of keeping possession
stay within X% of their values with no delay (X is tuned; 10% is
proposed), so the earlier of the two limits sets the deadline. This
gives each play a set of deadlines,
![](media/image1.gif){width="1.0277777777777777in"
height="0.19444444444444445in"}, one for each of its n tasks. The
deadline by which a role must be assigned is the deadline of that role's
first task.

**Subquestion 2: communication without sensing**

We collaborate with Lindsay on this work. We will provide her with graph
characteristics of our team's relative positioning during the course of
the play, that play's respective set of deadlines, which player fills
which role, and which player is the designated caller. By way of her
communication through graphs work, for each play we will receive back:

> · **Theoretical communication requirements.** The [theoretical k-f
> frontier without sensing]{.underline} for each play for a collection
> of starting positions, [the pairs of k and f that are just enough for
> every role to be filled within its tolerated delay.]{.underline}

Using the theoretical k-f frontier as a starting point for parameter
space exploration, we will experimentally determine:

> · **Simulated communication requirements.** The [simulated k-f
> frontier without sensing, found separately for each variant: (a) the
> perfect-view caller, which isolates communication delay and tests
> Lindsay's theory, and (b) the degraded-view caller, which is the
> reference for every comparison with sensing because it works from the
> same quality of information as the sensing level]{.underline}.
>
> More communication never hurts coordination, so success should hold
> whenever messages go to enough neighbors often enough. With k on the
> x-axis and f on the y-axis, we expect the k-f pairs for which tasks
> are completed by their deadlines to fill the region below a boundary f
> = f_max(k) that rises with k: with more neighbors, a message needs
> fewer relay hops, so longer gaps between messages are tolerated. The
> boundary is unlikely to be a straight line, and it moves in steps
> because k is an integer. Pairs near the y-axis, with few neighbors and
> long gaps, fail; pairs near the x-axis, with frequent messages,
> succeed. From the scatter plot, we define the k-f success surface,
> whose z-value approximates the probability that a particular k-f pair
> leads to a successfully executed play. The k-f frontier is a contour
> of this surface at a chosen success probability, for example 0.9.
> Choosing the cheapest point on the frontier needs a cost for
> communication, for example bandwidth proportional to k / f.
>
> As we experimentally vary f and k, we record the time a play is
> initiated and what time each role is filled. We compare this frontier
> with the theoretical frontier and determine the quantity of and reason
> for differences between the two.

-   **Risk from not meeting these requirements.** For each variant, with
    > less communication than its simulated k-f frontier without sensing
    > (fewer neighbors or longer gaps between messages), the rate of
    > endless switching between plays (due to delay of roles being
    > filled and another play's predicted value surpassing that of the
    > current play), splits of our team across more than one play (due
    > to delay of part of the team switching plays), late agreement on a
    > single play (missing a task deadline), and roles never filled.

**Subquestion 3: communication with sensing**

Turn on sensing, so players also catch on from teammates\' movement and
ball events, and sweep k and f from the k-f frontier without sensing of
the degraded-view caller (variant b) toward less communication (fewer
neighbors and longer gaps between messages), down to k = 0 (no
messages). Determine the simulated k-f frontier with sensing, the k-f
pairs for which the originally called play's deadlines are met OR, if a
switch to a reasonable play occurred, the k-f pairs for which the new
play's deadlines were met, measured from the new play's start. A switch
counts only if the new play's score is within s_tol of the original
play's score, both computed by the central system from its perfect view.
Regret is not used to accept a switch; it is reported separately at
every k-f pair (see Metrics). The score check is one deterministic
comparison per episode, free of replay noise, so the frontier is cheap
to map and stable; since the deadline condition already covers timing,
it isolates whether the team settled on a reasonable play, matching the
"similarly good" definition in work-plan step 2. Regret, which is noisy
and mixes the choice with how the play happened to go, still answers
research question 2; if switches that pass the score check keep showing
positive regret, s_tol should be tightened or the score revisited.

For each play, report:

-   **Simulated communication requirements.** Compute the k-f frontier
    > with sensing, while every role's assignment time meets the
    > deadlines in D for the executed play, as long as the executed
    > play's score remains within s_tol of the original play's score if
    > players agreed upon a different play (both scores computed by the
    > central system from its perfect view). Report the occurrences of
    > agreeing upon a play that is not within this tolerance. As before,
    > in determining the k-f frontier, we record the time that each play
    > was initiated and the times that each role was filled.

-   **Risk from not meeting these requirements.** With less
    > communication than the k-f frontier with sensing, the rate of
    > endless switching between plays, splits of our team across more
    > than one play, and late agreement on a single play.

-   **How the executed play compares to that called by the central
    > play-calling system given the starting pitch state.** Compute the
    > value of the new play and compare to the recorded value of the
    > original play and compare.

Report these across situations too, since near-tied moments should need
more communication.

**Needed links.** Beyond k\* and f\*, the most useful output for each
play is what subset of players must communicate, typically the initiator
and the roles with the tightest deadlines. A formation suits a play if
it keeps those pairs close to each other when the play starts (for
faster coordination), which ties these results to formation and play
design.

We also note that in case consensus is never reached a fallback is
required (e.g. the library's recycle_possession play, or continuous
passing to our players near the opponents with the highest "weakness"
scores, where we are most likely to keep the ball and turn possession in
that location into a goal).

### **Design considerations**

This section addresses the last research question, "Which design choices
minimize the costs and maximize the rewards of decentralized play
calling?". The cost and rewards we quantify in terms of regret (the
value of the play the central system called minus the value of what the
team actually did, computed the same way without and with sensing), the
difference between the k-f frontiers with sensing and with the
degraded-view caller and the rates of splits, switching, late agreement
and roles never filled with and without sensing.

**Method.** Start from a baseline configuration, with every choice at
its proposed starting value. Vary one choice at a time, holding the rest
at baseline, and rerun the frontier sweeps and the paired team
comparison. A choice helps if it lowers regret or the failure rates, or
lets the frontier reach less communication, by more than one standard
error. Choices that help are then combined and checked together, since
some interact: a larger switching margin and a caller hold-down both
damp switching, for example, so their gains may not add up.

**Calling and communication** (with and without sensing)

  -----------------------------------------------------------------------
  **Design choice**                       **What it trades off**
  --------------------------------------- -------------------------------
  Switching margin: how much better       Higher means less flip-flopping
  another play must look before a player  but slower agreement
  switches                                

  Caller hold-down: a new call cannot     Avoids switching caused by
  replace a recent one until the recent   message lag, but reacts more
  one has had time to reach every role    slowly

  Delay-aware calling: callers score      Fewer switches caused by
  plays at the delay their call will take message lag; needs a delay
  to arrive                               estimate

                                          

  Acknowledgements: players confirm       Callers can tell a failing play
  receipt of a call                       from one not yet heard, at the
                                          cost of more messages

  Message content: the call only, or full Richer messages may lower k\*
  beliefs                                 and f\*, at higher bandwidth

  Different k by position or by urgency   Spends links where they matter
                                          most; compare at equal total
                                          links

  Designated caller (without sensing):    A central caller reaches the
  which position calls, for example a     team in fewer relay hops; a
  central midfielder or the ball holder   caller near the ball sees the
                                          play develop best

                                          
  -----------------------------------------------------------------------

**Recognition and commitment** (with sensing)

  -----------------------------------------------------------------------
  **Design choice**                                **What it trades off**
  ------------------------------------------------ ----------------------
  Confidence threshold: how sure a player must be  Lower commits faster
  that the initiator (and maybe other players) are but more often wrongly
  executing play A before they also commit to play 
  A                                                

  Weight on committing actions: how strongly a     Higher speeds
  visible first step counts compared with gradual  agreement but can lock
  movement                                         in a misread start

  Recognizer training target: exact play names or  Tests whether
  value-aware soft targets                         forgiving good
                                                   mistakes improves
                                                   outcomes

  ~~Initiator adapts or persists~~                 ~~Adapting avoids
                                                   splits but can abandon
                                                   a better play~~
  -----------------------------------------------------------------------

**Consensus** (with sensing)

  -----------------------------------------------------------------------
  **Design choice**                **What it trades off**
  -------------------------------- --------------------------------------
  Consensus parameters thresh_d,   How strictly the consensus rules
  Δ, τ, thresh_g, t_h, thresh_u    filter plays and break ties

  ~~Update timing: everyone        ~~Taking turns should reduce cycling,
  together each tick, or in turn~~ at the cost of slower updates~~
  -----------------------------------------------------------------------

**What to report.** For each choice, the change in regret, frontier
position and outcome rates against the baseline, for each play and
overall, and the combined configuration that does best. Report
separately any choice that helps some plays and hurts others, since the
best setting may depend on the play: a fast counterattack may need a low
confidence threshold, a slow build-up a high one.

## **Metrics**

The same measures apply to both levels of decentralized play calling, so
each level can be compared with the other and with the central call. The
headline measures are regret and per-role slack.

-   **Regret.** The value of the play the central system called from the
    > same starting state in the recorded game, minus the value of what
    > the team actually did. Value is measured by xG difference (the xG
    > of our shots minus the xG of the opponent's shots), counted from
    > the start of the play to the end of that possession rather than
    > over a fixed window, so a play that sets up a later shot in the
    > same possession gets credit for it. Because many episodes contain
    > no shot, possession kept versus lost at the end of the possession,
    > or at a fixed cut-off if the possession runs long, is reported
    > alongside it as a second measure. EPV gained is not used for now
    > because the EPV proxy rests on the placeholder xT map; it can
    > replace xG difference once a calibrated xT map exists. Regret is
    > computed the same way at both levels, without and with sensing,
    > always against the central call. Settling on a different play
    > worth as much costs nothing; a negative regret means the team did
    > better than the recorded call. Each starting state is replayed
    > several times and means are compared with their standard errors.

-   **Per-role slack.** For each role, its deadline in D (the deadline
    > of the role's first task) minus the time its player became
    > available for it. Without sensing, that is when the player
    > received the call; with sensing, when it committed to the play. A
    > play is filled in time when every role has slack of zero or more.
    > Slack is also reported for every later task (its deadline minus
    > when it actually started), since a role assigned just in time can
    > push its later tasks, and tasks that depend on them, past their
    > deadlines.

-   **Time to agreement.** The first moment every role the agreed play
    > needs is held by a player committed to that same play, and stays
    > held. Plot the share of episodes still undecided against time.

-   **Transition cost.** The value lost to moves made before agreement,
    > compared with the same play coordinated instantly from the same
    > moment.

-   **Recognition accuracy** (with sensing only). How often players\'
    > beliefs name the right play at fixed times after the start; useful
    > for diagnosis only.

-   **Danger, weakness and urgency** defined in the "Danger, weakness
    > and urgency" section.

Every episode falls into one outcome class; report the rate of each at
each level.

  -----------------------------------------------------------------------
  **Outcome**   **Meaning**                                     **Good or
                                                                bad**
  ------------- ----------------------------------------------- ---------
  Agrees on the Everyone executes the designated caller's play  Good
  called play   (without sensing), or the highest-urgency       
                caller's play (with sensing; with no call, the  
                play the initiator started)                     

  Agrees on     Everyone executes a play different from that    Judged by
  another play  called                                          regret

  Splits        Two groups execute different plays and stay     Bad
                that way                                        

  Keeps         The play changes repeatedly without the team    Bad
  switching     settling                                        

  Agrees too    Agreement after a needed role\'s deadline       Bad
  late                                                          

  Role never    A needed role\'s player never hears of, or      Bad
  filled        catches on to, the play                         
  -----------------------------------------------------------------------

### **Tests**

Every test replays logged starting states exactly, so each comparison is
between the same moments. The delay-tolerance test of subquestion 1
comes first; the other tests are:

-   **Offline recognition.** Train the recognizer and measure its
    > accuracy and confidence at 0.2, 0.5, 1, 2 and 3 s after a play
    > starts, plus which plays are confused with each other.

-   **Frontier without sensing** (subquestion 2b). With the designated
    > caller and relay in place, for each of the two variants, sweep k
    > and f around Lindsay's theoretical frontier to find the simulated
    > frontier, then with less communication than it needs (fewer
    > neighbors or longer gaps between messages) to measure the outcome
    > rates.

-   **Frontier with sensing** (subquestions 3a and 3b). With sensing on,
    > sweep k and f from the degraded-view caller's frontier without
    > sensing toward less communication, down to k = 0. Include starting
    > states where two plays score almost the same, since that is where
    > ambiguity is real. Measure every quantity in Metrics, and compare
    > each executed play with the recorded call.

-   **Urgency self-assessment.** How accurate is a player's urgency
    > self-assessment? How often is their highest play ruled out by
    > other players?

-   **Which consensus rules actually break consensus?** Record which
    > consensus rules remove which plays for each player for consensus
    > rule design.

-   **Repositioning vs executing the best play given current
    > positioning.** Report how often the team repositions for a play,
    > and whether that play then beats the best play that was in reach,
    > with and without sensing.

-   **Team comparison.** Run these teams in the usual paired evaluation
    > against all seven opponent styles, to measure the costs and
    > rewards of each level against the central call:

  ---------------------------------------------------------------------------
  **Team**        **Coordination**
  --------------- -----------------------------------------------------------
  Central call    As today: the upper bound

  Without sensing The designated caller is given the central call and relays
  (a):            it with k and f on the frontier without sensing
  perfect-view    
  caller          

  Without sensing The designated caller ranks plays on its own degraded view
  (b):            and relays its call with k and f on the frontier without
  degraded-view   sensing
  caller          

  With sensing    High-urgency players call; calls are relayed with k and f
                  on the frontier with sensing; players also catch on and may
                  initiate

  Sensing only    k = 0: no messages; players catch on from movement and ball
                  events alone

  No coordination Instincts only: the lower bound
  ---------------------------------------------------------------------------

The design choices in Design considerations are varied one at a time in
the same paired evaluation and frontier sweeps.

Conditions are imposed rather than chosen, to check that the conclusions
hold: sight distance and the other information dials, covered in the
follow-on study below, and the held-out opponent styles.

The best diagnostic for a single episode is a plot of each player\'s
belief in each play over time, with the role deadlines marked.

### **Work Plan**

Seven steps. Steps 3 and 4 do not depend on each other and can run in
parallel.

**Before step 1:** implement the following and check each on logged
situations.

-   **Danger, weakness and urgency.** For example, a center-back marking
    > a striker who is running into the box as a cross comes in should
    > have high urgency.

    -   Determine the value for thresh_u -- what is a "relatively high"
        > urgency value in the recorded games?

    -   Compute what each player's self-assessed urgency value is.
        > Compute urgency based on the players and ball in each player's
        > own view, and compare it with the urgency computed from the
        > true state.

-   **Calling and relay.** Without sensing, the designated caller calls
    > plays, either given the central call (variant a) or ranking plays
    > on its own degraded view (variant b); with sensing, players whose
    > urgency is above thresh_u call their ranked plays. Players relay
    > calls to their k nearest teammates every f seconds. Players who
    > did not receive a call can potentially be available for a play if
    > sensing is turned on.

-   **Repositioning plays.** Write library plays, in the same format as
    > the others, whose job is to move players into the shape another
    > play needs rather than to gain value directly. Its value is the
    > set-up play\'s value once in shape, minus the risk while
    > repositioning. Check: in logged moments where a better play was
    > out of reach, does repositioning and then running it beat the best
    > play that was in reach? The generator can later learn such moves
    > itself.

1.  **Delay tolerance** (subquestion 1). Produce the value-against-delay
    > surfaces and the deadlines D for each play. Format into a
    > deliverable: D, the team's positions over each play, the role
    > assignments and the caller.

2.  **The consensus rules.** The consensus rules use D, which we just
    > computed. Now we identify which consensus rule removed which play
    > from consideration for each player, distinguishing from the rest
    > of the plays the play that was originally executed and those that
    > are "similarly good", whose score is within 10% of the original
    > play's score (both computed by the central system from its perfect
    > view). This can be in the form of a table, with a column for each
    > player and a row for each consensus rule, and the cells listing
    > which play a particular player removed from consideration based on
    > a particular consensus rule, listing plays in black text except
    > for the one originally executed and similarly good ones -- these
    > should be listed in green text. We produce these tables for
    > different consensus parameter values (thresh_d, Δ, τ, thresh_g,
    > t_h, thresh_u) to select optimal values for them. These parameters
    > and the consensus rules should be chosen so that a player removes
    > the play originally executed in the recorded game from
    > consideration only at a low rate, and so that at least one
    > "similarly good" play usually remains in consideration.

3.  **Play calling without sensing** (subquestion 2b). If we have
    > received Lindsay's theoretical frontier by this point, use it as a
    > starting point to find the simulated frontier. Otherwise, perform
    > a parameter search without this starting point and compare with
    > her theoretical frontier later. Explain the differences and
    > measure the outcome rates with less communication than it needs.

4.  **Record full tracking and train the recognizer offline.** Produces:
    > recognition curves over time and the plays most often confused.

5.  **Play calling with sensing** (subquestions 3a and 3b). Build the
    > decentralized loop (state updates, beliefs, consensus rules,
    > switching margin, fallback) and sweep k and f from the
    > degraded-view caller's frontier without sensing toward less
    > communication. Produces: the frontier with sensing, the outcome
    > rates, and how executed plays compare with the recorded calls.

6.  **Team comparison and design choices** in paired games. Produces:
    > the costs and rewards of each level against the central call, and
    > which design choices help most.

7.  **Extensions** below, starting with the follow-on on information
    > quality.

### **Extensions**

-   **Generated plays.** A recognizer trained on library plays cannot
    > name a play it has never seen. Test whether it can still predict
    > what each teammate needs: its role and target spot, rather than
    > the play\'s name.

-   **Held-out styles.** Check convergence against the two opponent
    > styles never used in training.

-   **Information quality.** The baseline uses one sight distance; the
    > follow-on study varies it and the other information dials.

-   **Opponents reading our plays.** The same recognizer can read the
    > other team\'s plays. Plays that are easy for teammates to
    > recognize are easy for opponents too, which raises a trade-off
    > between being readable and being predictable.

-   **Combat relevance.** Coordinating with limited links and without a
    > central call maps directly onto operating under jamming or
    > communications loss, with k and f as link limits.
