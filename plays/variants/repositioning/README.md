# Repositioning plays (decentralized play recognition study)

Plays whose job is to move players into the shape another play needs, rather than to gain value
directly (`sets_up: <play>`). The ranking values one at the set-up play's score as if in shape
(its triggers and hard gates not checked), minus the repositioning play's own risk, chain-depth,
fatigue, fit and assignment penalties. Each one's triggers require the set-up play to be out of
reach now and the ball holder to be safe enough to wait. Once in shape the play succeeds, and the
next decision can call the set-up play. Used as the library variant `repositioning`
(`load_variant_library("repositioning")`), so the opponent pool is unchanged.
