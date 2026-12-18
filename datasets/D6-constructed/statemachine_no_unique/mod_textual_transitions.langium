grammar statemachine_no_unique_mod_textual_transitions
Transition returns Transition: 'transition' source=[State:ID] '->' target=[State:ID] ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
