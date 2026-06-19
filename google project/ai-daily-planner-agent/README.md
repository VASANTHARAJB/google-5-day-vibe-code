graph TD
    User[User Input] --> Session[Session Manager]
    Session -->|Save State| DB[(session_state.json)]
    
    subgraph "Agent Workflow"
        Step1[Classifier Agent] --> Step2[Priority Agent]
        Step2 --> Step3[Scheduler Logic]
        
        subgraph "Tool Use"
            Step3 -->|Generate Python| Code[Code Execution Tool]
            Code -->|Return Result| Step3
        end
        
        Step3 --> Step4[Writer Agent]
    end
    
    Step4 --> Output[Final Markdown Plan]
    
    %% Styling
    style Code fill:#f9f,stroke:#333,stroke-width:2px
    style Session fill:#bbf,stroke:#333,stroke-width:2px