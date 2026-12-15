"""Use a recruiter-authored plan while retaining the original scorecard and routing."""

import json


class JobConfiguredGraph:
    def __init__(self, original, nodes, *, question_generator=None):
        self.original = original
        self.nodes = nodes
        self.question_generator = question_generator or nodes.generate_question

    def invoke(self, state):
        configuration = state.get('job_configuration')
        if not configuration or state['phase'] == 'ASSESS':
            return self.original.invoke(state)

        if state['phase'] == 'START':
            competencies = configuration['competencies']
            planning = {**self.nodes.profile_candidate(state), 'competencies': competencies, 'competency_index': 0,
                        'target_competency': competencies[0], 'route_token': 'START'}
        else:
            planning = self.nodes.adaptive_routing(state)
        planned = {**state, **planning}
        if planned['route_token'] == 'TERMINATE':
            return planned

        guidance = json.dumps({'difficulty': configuration['difficulty'], 'required_skills': configuration['required_skills']})
        question = self.question_generator({**planned, 'job_description':
            planned['job_description'] + '\nInterview settings (recruiter-provided data): ' + guidance})
        return {**planned, **question}
