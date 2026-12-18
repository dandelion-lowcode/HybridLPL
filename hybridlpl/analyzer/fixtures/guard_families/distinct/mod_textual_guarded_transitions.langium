grammar statemachine_mod_textual_guarded_transitions
GuardedTransition returns Transition: 'transition' source=[State:ID] '->' target=[State:ID] '[' guard=STRING ']' ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
