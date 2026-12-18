grammar CaponePL_PetriNets_txt_Read
Transition_Read returns Transition: 'transition_Read' '{' ('readPlaces' readPlaces+=[Place:ID] (',' readPlaces+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
