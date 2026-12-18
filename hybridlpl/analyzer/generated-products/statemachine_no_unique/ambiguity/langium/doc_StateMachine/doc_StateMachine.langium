grammar Statemachine_no_unique_cfg_14a7c744_doc_StateMachine

entry StateMachineDoc returns StateMachine: transitions+=Transition*;
Transition returns Transition: 'transition' source=[State:STRING] '->' target=[State:STRING] ';';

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
