grammar MerlinA_StateMachines_txt_Base
StateMachine returns StateMachine: 'stateMachine' name=ID '{' '}';
State returns State: 'state' name=ID '{' '}';
Initial returns Initial: 'initial' name=ID '{' '}';
Final returns Final: 'final' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
