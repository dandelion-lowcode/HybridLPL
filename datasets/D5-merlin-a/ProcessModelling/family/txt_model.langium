grammar MerlinA_ProcessModelling_txt_model
// workflow.langium: entry Model: (nodes+=Node | edges+=Edge | metaInfos+=MetaInfo)*; the top-level ProcessModel
// (models are forests, DATASET D1); its nodes and edges are the blocks attached to ProcessModel.nodes/edges
Model returns ProcessModel: 'Model' ';';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
