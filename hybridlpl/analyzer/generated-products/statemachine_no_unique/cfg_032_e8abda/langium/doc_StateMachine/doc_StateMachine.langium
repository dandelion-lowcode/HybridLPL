grammar Statemachine_no_unique_cfg_e8abda74_doc_StateMachine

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
    source: @State;
    target: @State;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
