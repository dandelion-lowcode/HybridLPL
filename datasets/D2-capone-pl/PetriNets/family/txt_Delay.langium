grammar CaponePL_PetriNets_txt_Delay
PetriNet_Delay returns PetriNet: 'petriNet_Delay' '{' ('time' time=INT)? '}';
Transition_Delay returns Transition: 'transition_Delay' '{' 'delay' delay=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
