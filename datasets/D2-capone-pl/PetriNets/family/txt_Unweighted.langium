grammar CaponePL_PetriNets_txt_Unweighted
Transition_Unweighted returns Transition: 'transition_Unweighted' '{' ('inPlaces' inPlaces+=[Place:ID] (',' inPlaces+=[Place:ID])*)? ('outPlaces' outPlaces+=[Place:ID] (',' outPlaces+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
