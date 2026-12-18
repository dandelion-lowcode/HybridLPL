grammar CaponeCS_StateMachines_txt_Events
// Langium Transition: event '=>' target
Transition_Events returns Transition: 'transition' from=[State:ID] event=ID '=>' to=[State:ID];
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
