from langgraph.graph import END, StateGraph

from app.graph import nodes
from app.graph.state import RAGState


def build_graph():
    g = StateGraph(RAGState)
    g.add_node('load_question_row', nodes.load_question_row)
    g.add_node('session_memory_load', nodes.session_memory_load)
    g.add_node('query_expand', nodes.query_expand)
    g.add_node('retrieve_hybrid', nodes.retrieve_hybrid)
    g.add_node('rerank_cross_encoder', nodes.rerank_cross_encoder)
    g.add_node('compose_grounded_answer', nodes.compose_grounded_answer)
    g.add_node('extract_claims', nodes.extract_claims_node)
    g.add_node('verify_claims_against_evidence', nodes.verify_claims_against_evidence)
    g.add_node('enforce_grounding_policy', nodes.enforce_grounding_policy)
    g.add_node('session_memory_update', nodes.session_memory_update)
    g.add_node('write_excel_row', nodes.write_excel_row)
    g.add_node('audit_log', nodes.audit_log)

    g.set_entry_point('load_question_row')
    g.add_edge('load_question_row', 'session_memory_load')
    g.add_edge('session_memory_load', 'query_expand')
    g.add_edge('query_expand', 'retrieve_hybrid')
    g.add_edge('retrieve_hybrid', 'rerank_cross_encoder')
    g.add_edge('rerank_cross_encoder', 'compose_grounded_answer')
    g.add_edge('compose_grounded_answer', 'extract_claims')
    g.add_edge('extract_claims', 'verify_claims_against_evidence')
    g.add_edge('verify_claims_against_evidence', 'enforce_grounding_policy')
    g.add_edge('enforce_grounding_policy', 'session_memory_update')
    g.add_edge('session_memory_update', 'write_excel_row')
    g.add_edge('write_excel_row', 'audit_log')
    g.add_edge('audit_log', END)

    return g.compile()
