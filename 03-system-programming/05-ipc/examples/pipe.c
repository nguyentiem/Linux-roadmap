#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int fd[2];
    if (pipe(fd) == -1) {
        perror("pipe");
        return EXIT_FAILURE;
    }
    pid_t child = fork();
    if (child == -1) {
        perror("fork");
        return EXIT_FAILURE;
    }
    if (child == 0) {
        close(fd[0]);
        ssize_t sent = write(fd[1], "A", 1);
        close(fd[1]);
        _exit(sent == 1 ? 0 : 1);
    }

    close(fd[1]);
    char byte;
    if (read(fd[0], &byte, 1) != 1 || byte != 'A') {
        fputs("Expected A\n", stderr);
        return EXIT_FAILURE;
    }
    printf("Data: %c\n", byte);
    ssize_t end = read(fd[0], &byte, 1);
    close(fd[0]);
    int status;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status) != 0 || end != 0) {
        fputs("Unexpected child status or missing EOF\n", stderr);
        return EXIT_FAILURE;
    }
    puts("EOF: 0, exit: 0");
    return EXIT_SUCCESS;
}
