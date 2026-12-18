grammar CaponePL_PetriNets_txt_Inhibitor
Transition_Inhibitor returns Transition: 'transition_Inhibitor' '{' ('inhibitorPlaces' inhibitorPlaces+=[Place:ID] (',' inhibitorPlaces+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
