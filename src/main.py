from agent.loop import run_agent


def main():
    history = []

    print("Агент поддержки магазина онлайн-курсов")
    print("Команды: /exit — выход, /reset — новый диалог")

    while True:
        user_message = input("\nВы: ").strip()

        if not user_message:
            continue

        if user_message.lower() == "/exit":
            print("До свидания!")
            break

        if user_message.lower() == "/reset":
            history.clear()
            print("История диалога очищена.")
            continue

        response = run_agent(
            user_message=user_message,
            history=history
        )

        print(f"\nАгент: {response}")


if __name__ == "__main__":
    main()