grammar MerlinTSE_RunningExample_txt_Base
PetriNet returns PetriNet: 'petriNet' '{' '}';
Place returns Place: 'place' name=ID '{' '}';
Transition returns Transition: 'transition' '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
