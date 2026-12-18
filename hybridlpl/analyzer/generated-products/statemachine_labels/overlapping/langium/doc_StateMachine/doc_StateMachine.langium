grammar Statemachine_labels_cfg_2c5fc924_doc_StateMachine

entry StateMachineDoc returns StateMachine: states+=State* transitions+=Transition*;
State returns State: 'state' name=(ID | STRING) ('as' label=STRING)?;
Transition returns Transition: 'transition' source=[State:ID] '->' target=[State:ID] ';';

interface StateMachine {
    states?: State[];
    transitions?: Transition[];
}
interface State {
    name: string;
    label?: string;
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
