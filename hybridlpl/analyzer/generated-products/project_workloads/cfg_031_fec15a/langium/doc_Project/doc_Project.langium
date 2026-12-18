grammar Project_workloads_cfg_fec15a49_doc_Project

entry ProjectDoc returns Project: people+=Person* tasks+=Task*;
Person returns Person: 'person' name=(ID | STRING);
Task returns Task: 'task' name=(ID | STRING);

interface Project {
    people?: Person[];
    tasks?: Task[];
    efforts?: Effort[];
}
interface Person {
    name: string;
}
interface Task {
    name: string;
}
interface Effort {
    months: number;
    task: @Task;
    person: @Person;
}

terminal BOOLEAN returns boolean: /(true|false)/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
hidden terminal WS: /\s+/;
