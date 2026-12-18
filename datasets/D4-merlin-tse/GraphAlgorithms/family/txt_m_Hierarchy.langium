grammar MerlinTSE_GraphAlgorithms_txt_m_Hierarchy
CompositeNode returns CompositeNode: 'compositeNode' '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
