grammar Guarded_workflows_modular_cfg_e4c61c55_doc_Workflow

entry WorkflowDoc returns Workflow: variables+=Variable*;
Variable returns Variable: 'var' name=(ID | STRING);

interface Workflow {
    activities?: Activity[];
    variables?: Variable[];
    flows?: FlowEdge[];
}
interface Activity {
    name: string;
}
interface Variable {
    name: string;
}
interface FlowEdge {
    source: @Activity;
    target: @Activity;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
