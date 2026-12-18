grammar Statemachine_guarded_cfg_ab8a7a24_doc_StateMachine

entry StateMachineDoc returns StateMachine: states+=State*;
State returns State: 'state' name=(ID | STRING);

interface StateMachine {
    states?: State[];
    transitions?: Transition[];
}
interface State {
    name: string;
}
interface Transition {
    guard: string;
    source: @State;
    target: @State;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
