grammar Guarded_workflows_cfg_a49c741e_doc_Workflow

entry WorkflowDoc returns Workflow: variables+=Variable*;
Variable returns Variable: 'var' name=(ID | STRING);
Guard returns Guard: 'when' varRef=[Variable:STRING] '>' threshold=INT ';';

interface Workflow {
    activities?: Activity[];
    variables?: Variable[];
    flows?: FlowEdge[];
}
interface Activity {
    name: string;
    guards?: Guard[];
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
    varRef: @Variable;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
