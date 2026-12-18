grammar Guarded_workflows_modular_cfg_81ad9790_doc_Workflow

entry WorkflowDoc returns Workflow: variables+=Variable* guards+=Guard*;
Variable returns Variable: 'var' name=(ID | STRING);
Guard returns Guard: 'guard' activity=[Activity:STRING] '->' varRef=[Variable:STRING] '>' threshold=INT ';';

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
