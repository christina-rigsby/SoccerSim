"""Decentralized play recognition study (docs/studies/decentralized_play_recognition/).

Can a team coordinate plays without a central caller, first with explicit communication alone
(a designated caller whose call is relayed to each player's k nearest teammates every f
seconds) and then with communication plus *sensing* (teammates catch on to the play from each
other's movement)? Modules:

- :mod:`.moments`: the recorded games (the central call, as today) and their play-call moments;
- :mod:`.replay`: replaying one moment exactly, with chosen players unaware of the play or chosen
  tasks held back, and the value of what follows (xG difference to the end of the possession,
  possession kept);
- :mod:`.delay`: the delay-tolerance test (value-against-delay surfaces and deadlines D);
- :mod:`.perception`: each player's own, degraded picture of the pitch;
- :mod:`.urgency`: danger, weakness and urgency;
- :mod:`.comms`: the relay network (k nearest teammates, every f seconds);
- :mod:`.caller`: play calling without sensing (designated caller, variants a and b);
- :mod:`.recognizer`: the learned model of which play each teammate is executing;
- :mod:`.consensus`: the seven consensus rules;
- :mod:`.sensing`: play calling with sensing;
- :mod:`.metrics`: regret, slack, time to agreement and outcome classes.
"""
