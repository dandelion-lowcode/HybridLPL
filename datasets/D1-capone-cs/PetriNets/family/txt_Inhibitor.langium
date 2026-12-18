grammar CaponeCS_PetriNets_txt_Inhibitor
Transition_Inhibitor returns Transition: 'Transition' ':' 'Inhibitor' inhibitorPlaces+=[Place:ID] ('and' inhibitorPlaces+=[Place:ID])* 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
