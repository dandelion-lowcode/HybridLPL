grammar MerlinTSE_StateMachines_txt_Base
FSM returns FSM: 'fSM' '{' '}';
State returns State: 'state' name=ID '{' '}';
Transition returns Transition: 'transition' '{' 'src' src=[State:ID] 'tar' tar=[State:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
