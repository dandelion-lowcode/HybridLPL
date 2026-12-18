grammar CaponeCS_StateMachines_txt_Base
// Langium statemachine: entry Statemachine ('statemachine' name=ID ...): the machine has no name here;
// its states and transitions are attached blocks
Statemachine returns StateMachine: 'statemachine';
// Langium State ('state' name=ID ... 'end'); the initial state is a flag of the state here
State returns State: 'state' name=ID ('initial' isInitial=BOOLEAN)? ('final' isFinal=BOOLEAN)? 'end';
// Langium Transition (event=[Event] '=>' state=[State], nested in its source state): the source is explicit
Transition returns Transition: 'transition' from=[State:ID] '=>' to=[State:ID];
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
