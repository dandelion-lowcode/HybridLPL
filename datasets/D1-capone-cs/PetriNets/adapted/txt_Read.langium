grammar CaponeCS_PetriNets_txt_Read
Transition_Read returns Transition: 'Transition' ':' 'Read' readPlaces+=[Place:ID] ('and' readPlaces+=[Place:ID])* 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
