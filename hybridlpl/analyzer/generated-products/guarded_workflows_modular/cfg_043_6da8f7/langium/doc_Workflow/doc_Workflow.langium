grammar Guarded_workflows_modular_cfg_6da8f71c_doc_Workflow

entry WorkflowDoc returns Workflow: variables+=Variable*;
Variable returns Variable: 'var' name=(ID | STRING);

interface Workflow {
    activities?: Activity[];
    variables?: Variable[];
    flows?: FlowEdge[];
    guards?: Guard[];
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
interface Guard {
    threshold: number;
    activity: @Activity;
    varRef: @Variable;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
