grammar CaponeCS_PetriNets_txt_Unweighted
Transition_Unweighted returns Transition: 'Transition' ':' ('From' inPlaces+=[Place:ID] ('and' inPlaces+=[Place:ID])*)? ('To' outPlaces+=[Place:ID] ('and' outPlaces+=[Place:ID])*)? 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
