grammar CaponeCS_PetriNets_txt_Weighted
Transition_Weighted returns Transition: 'Transition' ':' 'end';
Arc_From returns Arc: 'From' target=[Place:ID] ',' 'weight' ':' weight=INT;
Arc_To returns Arc: 'To' target=[Place:ID] ',' 'weight' ':' weight=INT;
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
