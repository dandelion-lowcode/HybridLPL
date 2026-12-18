grammar MerlinEx_PetriNets_txt_Base
PetriNet returns PetriNet: 'petriNet' '{' '}';
Place returns Place: 'place' name=ID '{' '}';
Transition returns Transition: 'transition' '{' ('ins' ins+=[Place:ID] (',' ins+=[Place:ID])*)? ('outs' outs+=[Place:ID] (',' outs+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
