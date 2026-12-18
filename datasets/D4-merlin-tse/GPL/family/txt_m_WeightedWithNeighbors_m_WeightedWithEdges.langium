grammar MerlinTSE_GPL_txt_m_WeightedWithNeighbors_m_WeightedWithEdges
Edge_m_WeightedWithNeighbors_m_WeightedWithEdges returns Edge: 'edge_m_WeightedWithNeighbors_m_WeightedWithEdges' name=ID '{' 'weight' weight=INT 'weight' weight=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
