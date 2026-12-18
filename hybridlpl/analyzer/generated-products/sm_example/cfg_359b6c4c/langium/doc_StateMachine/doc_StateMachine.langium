grammar Statemachine_cfg_359b6c4c_doc_StateMachine

entry StateMachineDoc returns StateMachine: transitions+=Transition*;
Transition returns Transition: 'transition' source=[State:ID] '->' target=[State:ID] '[' guard=STRING ']' ';';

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
