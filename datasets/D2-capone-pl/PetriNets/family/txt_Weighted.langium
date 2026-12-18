grammar CaponePL_PetriNets_txt_Weighted
Transition_Weighted returns Transition: 'transition_Weighted' '{' ('inPlaces' inPlaces+=[Arc:ID] (',' inPlaces+=[Arc:ID])*)? ('outPlaces' outPlaces+=[Arc:ID] (',' outPlaces+=[Arc:ID])*)? '}';
Arc returns Arc: 'arc' name=ID '{' 'weight' weight=INT 'target' target=[Place:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
