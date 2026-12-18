grammar project_workloads_mod_textual_people_tasks
Person returns Person: 'person' name=(ID | STRING);
Task returns Task: 'task' name=(ID | STRING);
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
